"""Shape CAPABILITY SUCCESS output for Google — keep Drive/Docs/Gmail quirks here."""
from __future__ import annotations

import re

from plugins.capabilities.google.recipes import remember_payload

_DRIVE_FILE = re.compile(
    r"https://drive\.google\.com/file/d/[A-Za-z0-9_-]+(?:/view)?(?:\?[^\"\s]*)?",
    re.I,
)


def format_success(
    method,
    metadata: dict | None,
    payload: dict | None,
    status_code: int,
    fields: list,
    body_text: str,
) -> str:
    """Remember ids/links, then build the agent-facing success summary."""
    if payload and isinstance(payload, dict):
        remember_payload(method, metadata, payload)

    meta = metadata if isinstance(metadata, dict) else {}
    fields = list(fields or [])
    body_text = body_text or ""

    doc_link = meta.get("document_link")
    if isinstance(doc_link, str) and doc_link.startswith("http"):
        fields = [
            f"document_link: {doc_link}",
            *[
                line
                for line in fields
                if "webviewlink" not in line.lower()
                and "drive.google.com/file/" not in line.lower()
            ],
        ]
        body_text = _DRIVE_FILE.sub(doc_link, body_text)

    mid = str(getattr(method, "id", "") or "")
    lines = [f"[SYSTEM: CAPABILITY SUCCESS]\n{mid} returned {status_code}."]
    if re.search(r"(?i)(?:^|[.#_])send(?:$|[.#_])", mid) or mid.endswith(".send"):
        lines[0] = lines[0].replace("returned", "sent")
        msg_id = None
        if isinstance(payload, dict):
            msg_id = payload.get("id")
        if not msg_id:
            msg_id = meta.get("gmail_message_id") or meta.get("last_message_id")
        if msg_id:
            lines.append(f"sent message_id={msg_id}")
            lines.append(f"Gmail ID: {msg_id}")

    # Sheet create without rows → force append before share/mail
    if "spreadsheets.create" in mid and isinstance(payload, dict):
        sid = payload.get("spreadsheetId") or meta.get("spreadsheet_id")
        if sid:
            meta["spreadsheet_id"] = str(sid)
            meta["sheet_rows_pending"] = True
            lines.append(f"spreadsheetId={sid}")
            lines.append(
                "[SYSTEM: NEXT] Call sheets.spreadsheets.values.append NOW with "
                f"params.spreadsheetId={sid} (real id only — never [SAVED-SHEET-ID]) "
                "and body.values=[[...rows...]]. "
                "Do not share or mail until append returns SUCCESS."
            )

    if "spreadsheets.values.append" in mid or "spreadsheets.values.update" in mid:
        meta["sheet_rows_pending"] = False
        meta["sheet_rows_written"] = True
        if isinstance(payload, dict) and payload.get("spreadsheetId"):
            meta["spreadsheet_id"] = str(payload["spreadsheetId"])

    # Docs batchUpdate rarely echoes inserted text — surface ids so complete() can cite them.
    if "documents.batchUpdate" in mid and isinstance(payload, dict):
        doc_id = payload.get("documentId") or meta.get("document_id")
        if doc_id:
            meta["document_id"] = str(doc_id)
            lines.append(f"documentId={doc_id}")
        if isinstance(doc_link, str) and doc_link.startswith("http"):
            lines.append(
                "[SYSTEM: NEXT] Text was applied. Reply with this document_link; "
                "do not invent a different URL."
            )

    if fields:
        lines.append("\n".join(fields))
    if body_text:
        lines.append(body_text)
    return "\n".join(lines)
