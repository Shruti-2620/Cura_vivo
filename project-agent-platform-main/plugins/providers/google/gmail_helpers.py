"""Shared Gmail watch / history helpers for Google automation."""
from __future__ import annotations

import asyncio
import base64
import logging
import os
from datetime import datetime, timezone
from typing import Any, Optional

import httpx

logger = logging.getLogger("providers.google.gmail")

GMAIL_API = "https://gmail.googleapis.com/gmail/v1/users/me"

# Transient network failures are common under Pub/Sub flood + Nango latency.
_TRANSIENT = (
    httpx.ConnectTimeout,
    httpx.ReadTimeout,
    httpx.WriteTimeout,
    httpx.ConnectError,
    httpx.ReadError,
    httpx.RemoteProtocolError,
    httpx.NetworkError,
)


def _headers(access_token: str) -> dict:
    return {"Authorization": f"Bearer {access_token}"}


def _gmail_timeout() -> httpx.Timeout:
    """Generous connect/read — ConnectTimeout was failing under webhook storms."""
    return httpx.Timeout(
        connect=float(os.getenv("GMAIL_HTTP_CONNECT_TIMEOUT", "20")),
        read=float(os.getenv("GMAIL_HTTP_READ_TIMEOUT", "45")),
        write=30.0,
        pool=30.0,
    )


async def _gmail_request(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    *,
    headers: dict,
    params: dict | None = None,
    json: dict | None = None,
    retries: int | None = None,
) -> httpx.Response:
    """GET/POST with retries on transient network errors (not on 4xx)."""
    attempts = retries if retries is not None else int(os.getenv("GMAIL_HTTP_RETRIES", "4"))
    last_exc: Exception | None = None
    for attempt in range(max(1, attempts)):
        try:
            if method.upper() == "POST":
                return await client.post(
                    url, headers=headers, params=params, json=json, timeout=_gmail_timeout()
                )
            return await client.get(
                url, headers=headers, params=params, timeout=_gmail_timeout()
            )
        except _TRANSIENT as e:
            last_exc = e
            delay = min(8.0, 0.4 * (2**attempt))
            logger.warning(
                "Gmail HTTP %s %s failed (%s) attempt %s/%s — retry in %.1fs",
                method.upper(),
                url.split("gmail.googleapis.com")[-1][:80],
                type(e).__name__,
                attempt + 1,
                attempts,
                delay,
            )
            await asyncio.sleep(delay)
    assert last_exc is not None
    raise last_exc


async def fetch_gmail_profile(client: httpx.AsyncClient, access_token: str) -> Optional[str]:
    res = await _gmail_request(
        client, "GET", f"{GMAIL_API}/profile", headers=_headers(access_token)
    )
    if res.status_code != 200:
        logger.warning("Gmail profile fetch failed: %s %s", res.status_code, res.text[:200])
        return None
    return res.json().get("emailAddress")


async def register_gmail_watch(client: httpx.AsyncClient, access_token: str) -> Optional[dict]:
    topic_name = os.getenv("GOOGLE_PUBSUB_TOPIC")
    if not topic_name:
        logger.warning("GOOGLE_PUBSUB_TOPIC is not set. Cannot register Gmail Watch.")
        return None

    payload = {"labelIds": ["INBOX"], "topicName": topic_name}
    res = await _gmail_request(
        client,
        "POST",
        f"{GMAIL_API}/watch",
        headers=_headers(access_token),
        json=payload,
    )
    if res.status_code != 200:
        logger.error("Gmail watch register failed: %s %s", res.status_code, res.text[:500])
        return None
    return res.json()


def parse_watch_expiration(expiration_ms: Any) -> Optional[datetime]:
    try:
        ms = int(expiration_ms)
        return datetime.fromtimestamp(ms / 1000.0, tz=timezone.utc)
    except Exception:
        return None


async def list_history_message_ids(
    client: httpx.AsyncClient,
    access_token: str,
    start_history_id: str,
) -> tuple[list[str], Optional[str], bool]:
    """
    Returns (message_ids, latest_history_id, history_expired).
    history_expired=True means startHistoryId is too old (404) and caller should reset.
    """
    message_ids: list[str] = []
    latest_history_id: Optional[str] = None
    page_token = None

    while True:
        params: dict[str, Any] = {
            "startHistoryId": start_history_id,
            "historyTypes": "messageAdded",
        }
        if page_token:
            params["pageToken"] = page_token

        try:
            res = await _gmail_request(
                client,
                "GET",
                f"{GMAIL_API}/history",
                headers=_headers(access_token),
                params=params,
            )
        except _TRANSIENT as e:
            logger.error("Gmail history list exhausted retries: %s", e)
            return [], None, False

        if res.status_code == 404:
            return [], None, True
        if res.status_code != 200:
            logger.error("Gmail history list failed: %s %s", res.status_code, res.text[:300])
            # hist=None signals ERROR — caller must NOT advance the history cursor
            return [], None, False

        data = res.json()
        latest_history_id = str(data.get("historyId") or latest_history_id or start_history_id)

        for entry in data.get("history", []) or []:
            for added in entry.get("messagesAdded", []) or []:
                msg = added.get("message") or {}
                mid = msg.get("id")
                labels = msg.get("labelIds") or []
                # Prefer inbox traffic; still include if labels missing
                if mid and (not labels or "INBOX" in labels or "UNREAD" in labels):
                    message_ids.append(mid)

        page_token = data.get("nextPageToken")
        if not page_token:
            break

    # Preserve order, unique
    seen = set()
    unique = []
    for mid in message_ids:
        if mid not in seen:
            seen.add(mid)
            unique.append(mid)
    return unique, latest_history_id, False


async def fetch_recent_inbox_message_ids(
    client: httpx.AsyncClient,
    access_token: str,
    max_results: int = 5,
) -> list[str]:
    try:
        res = await _gmail_request(
            client,
            "GET",
            f"{GMAIL_API}/messages",
            headers=_headers(access_token),
            params={"labelIds": ["INBOX"], "maxResults": max_results},
        )
    except _TRANSIENT as e:
        logger.error("Gmail recent inbox fetch failed: %s", e)
        return []
    if res.status_code != 200:
        return []
    return [m["id"] for m in res.json().get("messages", []) if m.get("id")]


async def fetch_message(
    client: httpx.AsyncClient,
    access_token: str,
    message_id: str,
    format: str = "full",
) -> Optional[dict]:
    """
    format=metadata — headers + snippet (cheap triage/dedup)
    format=full — full MIME including attachment parts (spawn/continue)
    """
    try:
        res = await _gmail_request(
            client,
            "GET",
            f"{GMAIL_API}/messages/{message_id}",
            headers=_headers(access_token),
            params={"format": format or "full"},
        )
    except _TRANSIENT as e:
        logger.warning("Gmail message fetch network error for %s: %s", message_id, e)
        return None
    if res.status_code != 200:
        logger.warning("Gmail message fetch failed for %s: %s", message_id, res.status_code)
        return None
    return res.json()


async def fetch_attachment_bytes(
    client: httpx.AsyncClient,
    access_token: str,
    message_id: str,
    attachment_id: str,
) -> bytes | None:
    try:
        res = await _gmail_request(
            client,
            "GET",
            f"{GMAIL_API}/messages/{message_id}/attachments/{attachment_id}",
            headers=_headers(access_token),
        )
    except _TRANSIENT as e:
        logger.warning("Gmail attachment fetch network error: %s", e)
        return None
    if res.status_code != 200:
        logger.warning("Gmail attachment fetch failed: %s", res.status_code)
        return None
    data = (res.json() or {}).get("data") or ""
    if not data:
        return None
    # Gmail uses URL-safe base64 without padding
    pad = "=" * (-len(data) % 4)
    try:
        return base64.urlsafe_b64decode(data + pad)
    except Exception as e:
        logger.warning("Gmail attachment decode failed: %s", e)
        return None


def extract_bytes_text(raw: bytes, mime_type: str = "", filename: str = "") -> str:
    """Best-effort text from an email attachment (PDF / plain / html)."""
    if not raw:
        return ""
    mime = (mime_type or "").lower()
    name = (filename or "").lower()
    if "pdf" in mime or name.endswith(".pdf"):
        try:
            try:
                import pymupdf as fitz
            except ImportError:
                import fitz  # PyMuPDF

            doc = fitz.open(stream=raw, filetype="pdf")
            parts = []
            for i, page in enumerate(doc):
                if i >= 12:
                    parts.append("\n...[additional PDF pages omitted]...")
                    break
                parts.append(page.get_text("text") or "")
            doc.close()
            return "\n".join(parts).strip()
        except Exception as e:
            logger.warning("PDF text extract failed (%s): %s", filename, e)
            return ""
    if mime.startswith("text/") or name.endswith((".txt", ".md", ".csv", ".json")):
        return raw.decode("utf-8", errors="ignore").strip()
    if "html" in mime or name.endswith((".html", ".htm")):
        try:
            from plugins.capabilities.mail import _strip_tags
            return _strip_tags(raw.decode("utf-8", errors="ignore")).strip()
        except Exception:
            return raw.decode("utf-8", errors="ignore").strip()
    return ""


async def load_inbound_materials(
    client: httpx.AsyncClient,
    access_token: str,
    message_id: str,
    meta: dict,
    *,
    max_chars: int = 12000,
) -> list[dict]:
    """Download + extract text from inbound attachments so the agent can understand before acting."""
    materials: list[dict] = []
    for part in (meta.get("attachment_parts") or [])[:5]:
        att_id = part.get("attachment_id")
        if not att_id:
            continue
        raw = await fetch_attachment_bytes(client, access_token, message_id, att_id)
        if not raw:
            materials.append({
                "filename": part.get("filename") or "attachment",
                "mime_type": part.get("mime_type") or "",
                "text": "",
                "error": "download_failed",
            })
            continue
        text = extract_bytes_text(raw, part.get("mime_type") or "", part.get("filename") or "")
        materials.append({
            "filename": part.get("filename") or "attachment",
            "mime_type": part.get("mime_type") or "",
            "text": (text or "")[:max_chars],
            "chars": len(text or ""),
        })
    return materials


def format_materials_block(materials: list[dict]) -> str:
    if not materials:
        return ""
    chunks = ["INBOUND MATERIALS (read these before you create/score/reply — do not invent placeholders):"]
    for m in materials:
        name = m.get("filename") or "attachment"
        text = (m.get("text") or "").strip()
        if m.get("error") and not text:
            chunks.append(f"--- {name}: FAILED TO LOAD ({m.get('error')}) ---")
            continue
        if not text:
            chunks.append(f"--- {name}: (no extractable text; still ground your work in the email body) ---")
            continue
        chunks.append(f"--- {name} ---\n{text}\n--- end {name} ---")
    return "\n\n".join(chunks)


def extract_message_meta(msg_data: dict) -> dict:
    headers_list = (msg_data.get("payload") or {}).get("headers", []) or []

    def header(name: str, default: str = "") -> str:
        return next((h["value"] for h in headers_list if h.get("name", "").lower() == name.lower()), default)

    def walk_parts(part: dict, atts: list | None = None) -> list[dict]:
        atts = atts if atts is not None else []
        filename = part.get("filename") or ""
        body = part.get("body") or {}
        att_id = body.get("attachmentId")
        mime = part.get("mimeType") or ""
        if filename and att_id:
            atts.append({
                "filename": filename,
                "attachment_id": att_id,
                "mime_type": mime,
                "size": body.get("size") or 0,
            })
        for sub in part.get("parts", []) or []:
            walk_parts(sub, atts)
        return atts

    att_objs = walk_parts(msg_data.get("payload") or {})
    att_names = [a["filename"] for a in att_objs]
    return {
        "subject": header("Subject", "No Subject"),
        "sender": header("From", "Unknown Sender"),
        "to": header("To", ""),
        "cc": header("Cc", ""),
        "message_id_hdr": header("Message-ID") or header("Message-Id"),
        "in_reply_to": header("In-Reply-To"),
        "references": header("References"),
        "snippet": msg_data.get("snippet", "") or "",
        "attachments": ", ".join(att_names) if att_names else "None",
        "attachment_parts": att_objs,
        "internal_date": int(msg_data.get("internalDate") or 0),
        "label_ids": msg_data.get("labelIds") or [],
        "thread_id": msg_data.get("threadId"),
    }



def upsert_watch_channel(
    db,
    user_id: int,
    watch_response: dict,
    email_address: Optional[str] = None,
):
    """Persist / refresh the gmail GoogleWatchChannel row (sync SQLAlchemy)."""
    from plugins.providers.google.models import GoogleWatchChannel

    history_id = str(watch_response.get("historyId") or "")
    expires_at = parse_watch_expiration(watch_response.get("expiration"))
    channel_key = f"gmail-{user_id}"

    channel = db.query(GoogleWatchChannel).filter(
        GoogleWatchChannel.user_id == user_id,
        GoogleWatchChannel.service_name == "gmail",
    ).first()

    if not channel:
        channel = GoogleWatchChannel(
            user_id=user_id,
            service_name="gmail",
            channel_id=channel_key,
            resource_id=watch_response.get("resourceId") or channel_key,
            is_active=True,
            last_history_id=history_id or None,
            expires_at=expires_at,
        )
        db.add(channel)
    else:
        channel.channel_id = channel_key
        channel.resource_id = watch_response.get("resourceId") or channel.resource_id or channel_key
        channel.is_active = True if channel.is_active is None else channel.is_active
        if history_id:
            try:
                if not channel.last_history_id or int(history_id) >= int(channel.last_history_id):
                    channel.last_history_id = history_id
            except ValueError:
                channel.last_history_id = history_id
        if expires_at:
            channel.expires_at = expires_at

    db.commit()
    return channel
