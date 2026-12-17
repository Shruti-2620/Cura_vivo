"""Prep Google API calls before the generic HTTP builder runs."""
from __future__ import annotations

from plugins.capabilities.richtext import md_to_html


def uses_raw_mail(method) -> bool:
    return "raw" in (getattr(method, "body_fields", None) or ())


def apply_mail_sugar(method, body: dict) -> dict:
    """Gmail (and similar) want base64url RFC 822 in ``raw``, not a freeform body."""
    if not isinstance(body, dict):
        return body
    if "raw" not in (method.body_fields or ()):
        return body
    email = body.get("email")
    if not isinstance(email, dict):
        if any(k in body for k in ("to", "subject", "markdown", "html", "text")):
            email = {
                k: body[k]
                for k in (
                    "to", "subject", "markdown", "html", "text",
                    "cc", "bcc", "from", "in_reply_to", "references",
                )
                if k in body
            }
        else:
            return body
    if body.get("raw"):
        return {k: v for k, v in body.items() if k != "email"}

    from plugins.capabilities.mail import build_rfc822, _strip_tags

    # Markdown from recipes is canonical — never let agent html keep a Drive file/view link.
    if email.get("markdown"):
        html = md_to_html(str(email["markdown"]))
        text = _strip_tags(html)
    else:
        html = email.get("html") or ""
        text = str(email.get("text") or "")
        if not text and html:
            text = _strip_tags(str(html))
    drop = {
        "email", "to", "subject", "markdown", "html", "text",
        "cc", "bcc", "from", "in_reply_to", "references",
    }
    rest = {k: v for k, v in body.items() if k not in drop}
    rest["raw"] = build_rfc822(
        to=email.get("to"),
        subject=str(email.get("subject") or ""),
        html=str(html or ""),
        text=str(text or ""),
        cc=email.get("cc"),
        bcc=email.get("bcc"),
        from_addr=str(email.get("from") or ""),
        in_reply_to=str(email.get("in_reply_to") or ""),
        references=str(email.get("references") or ""),
    )
    return rest


def fold_media_into_mail(body: dict | None, media: dict) -> dict:
    """Gmail /upload rejects text/html — fold mistaken media into email markdown."""
    filled = dict(body or {})
    email = dict(filled.get("email") or {})
    content = media.get("content")
    if content in (None, ""):
        return filled
    text = content.decode("utf-8", "ignore") if isinstance(content, bytes) else str(content)
    if not email.get("markdown") and not email.get("html") and not email.get("text"):
        if str(media.get("convert_from") or "").lower() in ("markdown", "md") or not media.get("mime_type"):
            email["markdown"] = text
        elif str(media.get("mime_type") or "").startswith("text/html"):
            email["html"] = text
        else:
            email["text"] = text
    if email:
        filled["email"] = email
    return filled


def prepare_call(method, params: dict | None, body: dict | None, media: dict | None) -> tuple:
    """Return (params, body, media) safe for the generic build_request."""
    params = dict(params or {})
    body = dict(body) if isinstance(body, dict) else body

    if "{userId}" in (method.path or "") or "{userId}" in (getattr(method, "upload_path", "") or ""):
        params.setdefault("userId", "me")

    if media and uses_raw_mail(method):
        body = fold_media_into_mail(body if isinstance(body, dict) else {}, media)
        media = None

    if isinstance(body, dict):
        body = apply_mail_sugar(method, body)

    return params, body, media
