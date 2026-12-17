"""RFC 822 message building.

Mail format is an open standard, not a vendor API. Providers that accept a raw
message all want the same bytes, so hand-rolling this per run is how encoding
errors happen.
"""
from __future__ import annotations

import base64
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText


def build_rfc822(
    to,
    subject: str = "",
    html: str = "",
    text: str = "",
    cc=None,
    bcc=None,
    from_addr: str = "",
    in_reply_to: str = "",
    references: str = "",
) -> str:
    """Return the message base64url encoded, which is what raw-message APIs take."""
    recipients = ", ".join(to) if isinstance(to, (list, tuple)) else str(to or "")
    if not recipients:
        raise ValueError("a message needs at least one recipient")

    body_text = text or _strip_tags(html)
    if html:
        message = MIMEMultipart("alternative")
        message.attach(MIMEText(body_text, "plain", "utf-8"))
        message.attach(MIMEText(html, "html", "utf-8"))
    else:
        message = MIMEText(body_text, "plain", "utf-8")

    message["To"] = recipients
    message["Subject"] = subject or ""
    if from_addr:
        message["From"] = from_addr
    if cc:
        message["Cc"] = ", ".join(cc) if isinstance(cc, (list, tuple)) else str(cc)
    if bcc:
        message["Bcc"] = ", ".join(bcc) if isinstance(bcc, (list, tuple)) else str(bcc)
    # Without these a reply starts a new conversation in the recipient's client.
    if in_reply_to:
        message["In-Reply-To"] = in_reply_to
        message["References"] = references or in_reply_to
    elif references:
        message["References"] = references

    return base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")


def _strip_tags(html: str) -> str:
    import re

    if not html:
        return ""
    text = re.sub(r"(?is)<(script|style).*?</\1>", "", html)
    text = re.sub(r"(?i)<br\s*/?>|</p>|</h[1-6]>|</li>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    import html as html_mod

    text = html_mod.unescape(text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()
