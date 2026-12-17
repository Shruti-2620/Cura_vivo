"""Fill Google Workspace calls from task state the way a human would remember the job."""
from __future__ import annotations

import re

from plugins.capabilities.call import CallProblem
from plugins.capabilities.google.adapt import uses_raw_mail

_DRIVE_LINK = re.compile(r"https://(?:docs|drive)\.google\.com/\S+", re.I)
_DRIVE_FILE_ID = re.compile(
    r"https://(?:drive\.google\.com/file/d/|docs\.google\.com/(?:document|spreadsheets|presentation)/d/)([A-Za-z0-9_-]+)",
    re.I,
)
_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_PLACEHOLDER_SIG = re.compile(
    r"(?i)\b(?:best|regards|cheers|thanks)?[,]?\s*(?:my name|your name|\[(?:your )?name\]|\{name\}|<name>)\s*$"
)


def _task_documents(metadata: dict | None) -> list:
    if not metadata or not isinstance(metadata.get("documents"), list):
        return []
    return [d for d in metadata["documents"] if isinstance(d, dict) and d.get("content")]


def _objective(metadata: dict | None) -> str:
    if not metadata:
        return ""
    for key in ("objective", "goal", "task", "title", "user_goal"):
        value = metadata.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return ""


def _title_from_task(metadata: dict | None, default: str = "Untitled") -> str:
    docs = _task_documents(metadata)
    if docs:
        title = (
            docs[-1].get("title")
            or docs[-1].get("name")
            or docs[-1].get("filename")
        )
        if title and not _looks_like_objective_dump(str(title)):
            return str(title).replace(".md", "").strip() or default
    # Prefer an explicit file/doc name stored from a prior find/create.
    if metadata:
        for key in ("document_title", "file_name", "found_file_name"):
            named = metadata.get(key)
            if isinstance(named, str) and named.strip() and not _looks_like_objective_dump(named):
                return named.strip()[:80]
    obj = _objective(metadata).strip()
    if obj:
        # Prefer the inbound email Snippet — that is what the human asked to title the file.
        snip = re.search(r"(?im)^Snippet:\s*(.+)$", obj)
        snip_text = (snip.group(1) if snip else "") or ""
        for blob in (snip_text, obj):
            if not blob:
                continue
            quoted = re.search(
                r'(?i)\b(?:titled|named|called|file\s+named)\s+[\"“‘\'](.+?)[\"”’\']',
                blob,
            )
            if quoted and not _looks_like_objective_dump(quoted.group(1)):
                return quoted.group(1).strip()[:80] or default
            # "Doc titled Webhook Test" / "document titled Webhook Test," — no quotes
            bare = re.search(
                r"(?i)\b(?:google\s+)?(?:doc|document|sheet|slides?|file)\s+"
                r"(?:titled|named|called)\s+([A-Za-z0-9][\w .+\-]{1,60}?)(?=[,.;\n]|(\s+and\b)|(\s+share\b)|$)",
                blob,
            )
            if bare and not _looks_like_objective_dump(bare.group(1)):
                return bare.group(1).strip(" .,;:")[:80] or default
            bare2 = re.search(
                r"(?i)\b(?:titled|named|called)\s+([A-Za-z0-9][\w .+\-]{1,60}?)(?=[,.;\n]|(\s+and\b)|(\s+share\b)|$)",
                blob,
            )
            if bare2 and not _looks_like_objective_dump(bare2.group(1)):
                return bare2.group(1).strip(" .,;:")[:80] or default
        # Find/search prompts — never use "Find my Drive file named …" as the mail title.
        if re.match(r"(?i)^(find|search|locate|look\s+up)\b", obj):
            bare = re.search(
                r'(?i)\b(?:named|called)\s+([A-Za-z0-9][\w .+\-]{1,60})',
                obj,
            )
            if bare:
                return bare.group(1).strip(" .,;:")[:80] or default
            return default
        cleaned = re.sub(
            r"(?i)^(write|create|make|draft|send|share)\b.*?\b(on|about|titled)\s+",
            "",
            obj,
        ).strip()
        cleaned = cleaned.strip(" \"'“”‘’")
        if _looks_like_objective_dump(cleaned) or _looks_like_objective_dump(obj):
            return default
        words = re.findall(r"[A-Za-z0-9]+", cleaned or obj)
        if words:
            return " ".join(words[:8])[:80]
    return default


def _looks_like_objective_dump(text: str) -> bool:
    """True when a 'title' is actually the digital-twin objective preamble."""
    t = (text or "").strip()
    if not t:
        return True
    if re.match(r"(?i)^digital\s+twin\b", t):
        return True
    if re.search(r"(?i)\bact as the mailbox\b", t):
        return True
    if re.search(r"(?i)\b(msg_id|thread_id|required behavior)\b", t):
        return True
    if len(t) > 90:
        return True
    return False


def _title_from_mail(email: dict, metadata: dict | None, default: str = "Document") -> str:
    """Prefer task title; fall back to a useful subject line."""
    title = _title_from_task(metadata, "")
    if title and title.lower() not in ("untitled", "document", ""):
        return title
    subject = str((email or {}).get("subject") or "").strip()
    if subject:
        cleaned = re.sub(
            r"(?i)^(access to|sharing|fw:|fwd:|re:)\s+",
            "",
            subject,
        ).strip()
        cleaned = re.sub(r"(?i)\s+document\s*$", "", cleaned).strip()
        if cleaned:
            return cleaned[:80]
    return title or default


def recipients_from(metadata: dict | None, body: dict | None = None) -> list[str]:
    """Emails the human is talking about — objective, prior mail, share targets."""
    found: list[str] = []
    seen: set[str] = set()

    def add(raw):
        if raw is None:
            return
        if isinstance(raw, (list, tuple)):
            for item in raw:
                add(item)
            return
        text = str(raw)
        for match in _EMAIL.findall(text):
            lower = match.lower()
            if lower not in seen:
                seen.add(lower)
                found.append(match)

    if metadata:
        add(metadata.get("recipient_emails"))
        add(metadata.get("recipients"))
        add(_objective(metadata))
    if isinstance(body, dict):
        email = body.get("email") if isinstance(body.get("email"), dict) else body
        add(email.get("to") if isinstance(email, dict) else None)
        add(body.get("emailAddress"))
        add(body.get("to"))
    return found


def remember_recipients(metadata: dict | None, body: dict | None = None) -> None:
    if metadata is None:
        return
    current = list(metadata.get("recipient_emails") or [])
    for addr in recipients_from(metadata, body):
        if addr.lower() not in {a.lower() for a in current}:
            current.append(addr)
    if current:
        metadata["recipient_emails"] = current


def _fill_media(media: dict | None, metadata: dict | None) -> dict | None:
    if not isinstance(media, dict):
        return media
    content = media.get("content")
    wants_saved = content in (None, "", "document_text") or (
        isinstance(content, str) and content.strip() in ("document_text", "{{document_text}}")
    )
    if not wants_saved:
        return media
    docs = _task_documents(metadata)
    if not docs:
        return media
    filled = dict(media)
    filled["content"] = docs[-1]["content"]
    filled.setdefault("convert_from", "markdown")
    return filled


# ---------------------------------------------------------------------------
# LINK CLAUSE (Google Workspace)
# - Docs / Sheets / Slides → product URLs on docs.google.com (never Drive file/d/…).
#   Viewer share (default): …/view   |   Editor share (only if user asked): …/edit
#   Permission ACL is separate: role=reader unless the ask says editor/commenter.
# - Binaries only (zip, pdf, images, video, Office blobs, unknown uploads) →
#   Drive https://drive.google.com/file/d/{id}/view after share.
# ---------------------------------------------------------------------------

_BINARY_MIME_MARKERS = (
    "pdf",
    "image/",
    "video/",
    "audio/",
    "zip",
    "gzip",
    "tar",
    "octet-stream",
    "msword",
    "officedocument",
    "vnd.ms-",
    "text/plain",
    "text/csv",
    "application/json",
)


def _is_binary_mime(mime: str) -> bool:
    m = (mime or "").lower()
    if not m:
        return False
    if m.startswith("application/vnd.google-apps."):
        return False
    return any(x in m for x in _BINARY_MIME_MARKERS)


def _workspace_kind(
    mime: str = "",
    metadata: dict | None = None,
    title: str = "",
) -> str:
    """Return document | spreadsheet | presentation | binary | \"\"."""
    mime = str(mime or (metadata or {}).get("document_mime_type") or "").lower()
    if _is_binary_mime(mime):
        return "binary"
    if (metadata or {}).get("spreadsheet_id") or "spreadsheet" in mime or "google-apps.spreadsheet" in mime:
        return "spreadsheet"
    if (metadata or {}).get("presentation_id") or "presentation" in mime or "google-apps.presentation" in mime:
        return "presentation"
    if "google-apps.document" in mime or mime in ("document", "doc"):
        return "document"
    blob = f"{_objective(metadata)} {title} {mime}".lower()
    if re.search(r"\b(sheet|spreadsheet|tracker)\b", blob):
        return "spreadsheet"
    if re.search(r"\b(slide|slides|deck|presentation)\b", blob):
        return "presentation"
    if re.search(r"\b(doc|document|brief|google\s+doc)\b", blob):
        return "document"
    if re.search(r"\b(zip|pdf|attachment|upload|binary)\b", blob):
        return "binary"
    # Native Workspace id stored without mime — treat as Doc (Drive file/view is wrong).
    if (metadata or {}).get("document_file_id") and not _is_binary_mime(mime):
        return "document"
    return ""


def _share_role(metadata: dict | None, body: dict | None = None) -> str:
    """Viewer (reader) by default; elevate only when the *user ask* explicitly says so.

    Do not trust a lone body.role=writer from the model — only the objective / task text.
    """
    blob = _objective(metadata).lower()
    if re.search(
        r"\b(as\s+)?(an?\s+)?(editor|writer)\b|\b(edit|write)\s+access\b|\bcan\s+edit\b|"
        r"\bwith\s+(edit|write)\b|\brole\s*[:=]\s*(writer|editor)\b",
        blob,
    ):
        return "writer"
    if re.search(
        r"\b(as\s+)?(an?\s+)?commenter\b|\bcomment\s+access\b|\bcan\s+comment\b|"
        r"\brole\s*[:=]\s*commenter\b",
        blob,
    ):
        return "commenter"
    return "reader"


def _link_access(metadata: dict | None = None) -> str:
    """URL path access: viewer (default) or edit — mirrors share role from the user ask."""
    role = _share_role(metadata) if metadata is not None else "reader"
    if role == "writer":
        return "edit"
    return "view"


def link_from_file_id(
    file_id: str,
    mime_type: str = "",
    *,
    access: str = "view",
) -> str:
    """Build the correct open URL for this file kind (see LINK CLAUSE above)."""
    file_id = str(file_id or "").strip()
    if not file_id:
        return ""
    path = "edit" if str(access or "").lower() in ("edit", "editor", "writer", "write") else "view"
    kind = _workspace_kind(mime_type)
    mime_l = str(mime_type or "").lower()
    if kind == "spreadsheet" or "spreadsheet" in mime_l:
        return f"https://docs.google.com/spreadsheets/d/{file_id}/{path}"
    if kind == "presentation" or "presentation" in mime_l:
        return f"https://docs.google.com/presentation/d/{file_id}/{path}"
    if kind == "document" or mime_l in ("document", "doc") or "google-apps.document" in mime_l:
        return f"https://docs.google.com/document/d/{file_id}/{path}"
    # Binary / unknown upload — Drive preview only.
    return f"https://drive.google.com/file/d/{file_id}/view"


def normalize_workspace_link(
    url: str,
    mime_type: str = "",
    *,
    access: str = "view",
) -> str:
    """Rewrite to product URL for Workspace files; keep Drive only for binaries."""
    if not isinstance(url, str) or not url.startswith("http"):
        return ""
    cleaned = url.rstrip(".,);]")
    mime = str(mime_type or "").lower()
    path = "edit" if str(access or "").lower() in ("edit", "editor", "writer", "write") else "view"
    for product, kind in (
        ("document", "document"),
        ("spreadsheets", "spreadsheet"),
        ("presentation", "presentation"),
    ):
        if f"docs.google.com/{product}/" in cleaned:
            mid = _DRIVE_FILE_ID.search(cleaned)
            return link_from_file_id(mid.group(1), kind, access=path) if mid else cleaned.split("?")[0]
    mid = _DRIVE_FILE_ID.search(cleaned)
    if not mid:
        return cleaned
    kind = _workspace_kind(mime)
    if kind == "binary" or _is_binary_mime(mime):
        return cleaned.split("?")[0]
    if kind in ("document", "spreadsheet", "presentation"):
        return link_from_file_id(mid.group(1), kind, access=path)
    return cleaned.split("?")[0]


def prefer_openable_workspace_link(
    link: str,
    metadata: dict | None = None,
    *,
    title: str = "",
) -> str:
    """Apply LINK CLAUSE using task metadata.

    Docs/Sheets/Slides → docs.google.com (/view for viewer, /edit only if user asked editor).
    Zip/PDF/other binaries → drive.google.com/file/…/view only.
    """
    if not isinstance(link, str) or not link.startswith("http"):
        return link or ""
    mime = str((metadata or {}).get("document_mime_type") or "")
    kind = _workspace_kind(mime, metadata, title)
    access = _link_access(metadata)
    mid = _DRIVE_FILE_ID.search(link)
    if kind in ("document", "spreadsheet", "presentation") and mid:
        return link_from_file_id(mid.group(1), kind, access=access)
    if kind == "binary" and mid:
        return f"https://drive.google.com/file/d/{mid.group(1)}/view"
    if "drive.google.com/file/" in link and mid and (metadata or {}).get("document_file_id"):
        return link_from_file_id(mid.group(1), kind or "document", access=access)
    # Already a docs.google.com URL — normalize path to match share role.
    if "docs.google.com/" in link and mid:
        k = kind or (
            "spreadsheet"
            if "spreadsheets" in link
            else "presentation"
            if "presentation" in link
            else "document"
        )
        return link_from_file_id(mid.group(1), k, access=access)
    return normalize_workspace_link(link, mime or kind, access=access) or link


def _link_in_text(*parts) -> str:
    blob = " ".join(str(p or "") for p in parts)
    match = _DRIVE_LINK.search(blob)
    if not match:
        return ""
    return normalize_workspace_link(match.group(0).rstrip(".,);]"))


def latest_doc_link(metadata: dict | None) -> str:
    if not metadata:
        return ""
    mime = str(metadata.get("document_mime_type") or "")
    access = _link_access(metadata)
    # Prefer rebuilding from id — Drive webViewLink is often file/d/.../view even for Docs.
    file_id = metadata.get("document_file_id") or metadata.get("spreadsheet_id") or metadata.get(
        "presentation_id"
    )
    if file_id:
        kind = mime
        if metadata.get("spreadsheet_id") and str(file_id) == str(metadata.get("spreadsheet_id")):
            kind = "spreadsheet"
        elif metadata.get("presentation_id") and str(file_id) == str(metadata.get("presentation_id")):
            kind = "presentation"
        elif metadata.get("document_file_id") and str(file_id) == str(metadata.get("document_file_id")):
            # document_file_id is only stored for real Docs / google-apps.document creates.
            if "google-apps.document" in mime or mime in ("", "document", "doc") or not mime:
                kind = "document"
            elif "spreadsheet" in mime or "presentation" in mime:
                kind = mime
            else:
                # Non-Doc upload mistakenly stored — keep Drive preview.
                kind = mime
        elif not kind:
            kind = "document"
        return link_from_file_id(str(file_id), kind, access=access)
    for key in ("document_link", "webViewLink", "web_view_link"):
        value = metadata.get(key)
        if isinstance(value, str) and value.startswith("http"):
            return prefer_openable_workspace_link(value, metadata)
    for summary in reversed(list((metadata.get("capability_calls") or {}).values())):
        if not isinstance(summary, str):
            continue
        found = _link_in_text(summary)
        if found:
            return prefer_openable_workspace_link(found, metadata)
        id_match = re.search(r"\bid=([A-Za-z0-9_-]{20,})\b", summary)
        if id_match:
            return link_from_file_id(id_match.group(1), "document", access=access)
        doc_match = re.search(r"\bdocumentId[=:\s]+([A-Za-z0-9_-]{20,})\b", summary)
        if doc_match:
            return link_from_file_id(doc_match.group(1), "document", access=access)
    return ""


def _inbound_portion(metadata: dict | None) -> str:
    """Subject/snippet/from of the mail — not DIGITAL TWIN Required behavior text.

    The standing instructions mention Doc/Sheet/share/mail for every twin job; using
    that blob to detect 'doc delivery' wrongly blocks plain Task confirmations.
    """
    text = _objective(metadata)
    cut = re.split(r"(?is)\nRequired behavior\b", text, maxsplit=1)[0]
    cut = re.split(r"(?is)\nINBOUND MATERIALS\b", cut, maxsplit=1)[0]
    return cut.strip()


def _forbids_creating_doc(metadata: dict | None) -> bool:
    """Objective says not to create a Doc first — do not trust stale metadata links."""
    obj = _objective(metadata).lower()
    return bool(
        re.search(
            r"\b(do not|don't|dont|without)\b.{0,40}\b(creat(e|ing)|mak(e|ing)|invent)\b.{0,40}\b(doc|document|sheet|file)?",
            obj,
        )
    )


def _mail_blob(metadata: dict | None, email: dict) -> str:
    return " ".join(
        str(x or "")
        for x in (
            _inbound_portion(metadata),
            email.get("subject"),
            email.get("markdown"),
            email.get("html"),
            email.get("text"),
        )
    ).lower()


def _doc_delivery_task(metadata: dict | None, email: dict) -> bool:
    """True when the *current* ask is to deliver a file (doc/sheet/slide), not just mail.

    Driven by inbound ask + this mail's wording — never by twin boilerplate, and
    never by leftover panel documents alone.
    """
    inbound = _inbound_portion(metadata).lower()
    mail_only = " ".join(
        str((email or {}).get(k) or "")
        for k in ("subject", "markdown", "html", "text")
    ).lower()
    ask = f"{inbound}\n{mail_only}"

    # Deadline / note-it / Google Task confirmations — plain reply, no Drive link
    if re.search(
        r"(?i)\b(project completion|google tasks?|to[- ]?do|deadline|remind|"
        r"please note|follow[- ]?up|action items?|note it)\b",
        ask,
    ) and not re.search(
        r"(?i)\b(evaluat|score|out of\s*\d+|spreadsheet|google\s+doc|"
        r"attach(ment)?|share (the )?(doc|file|sheet|link))\b",
        ask,
    ):
        return False

    if _forbids_creating_doc(metadata):
        # Twin rule 0b / user said don't invent a Doc — this send is not file delivery
        if not re.search(
            r"(?i)\b(evaluat|score|out of\s*\d+|spreadsheet|attach|"
            r"share (the )?(doc|file|sheet))\b",
            ask,
        ):
            return False

    # Panel docs only count when the inbound ask also wants a file
    if _task_documents(metadata):
        if re.search(
            r"(?i)\b(document|google\s+doc|docs?\b|spreadsheet|sheet|"
            r"presentation|slide|deck|attach|file)\b",
            inbound,
        ):
            return True
        return False

    blob = ask
    return bool(
        re.search(
            r"\b(document|google\s+doc|docs?\b|drive|spreadsheet|sheet|presentation|slide|deck)\b",
            blob,
        )
        and re.search(r"\b(send|share|mail|email|attach|link)\b", blob)
    )


def ensure_upload_media(method, media: dict | None, metadata: dict | None) -> dict | None:
    """Attach task markdown for Drive uploads — never for Gmail raw send."""
    if uses_raw_mail(method):
        return None
    if media:
        return _fill_media(media, metadata)
    if not getattr(method, "upload_path", ""):
        return media
    if not _task_documents(metadata):
        return media
    return _fill_media({"content": "document_text", "convert_from": "markdown"}, metadata)


def ensure_create_body(method, body: dict | None, metadata: dict | None) -> dict | None:
    """Drive files.create / Docs documents.create — real Google Doc, not a bare upload."""
    mid = str(getattr(method, "id", ""))
    filled = dict(body) if isinstance(body, dict) else {}
    good = _title_from_task(metadata, "Document")
    if "files.create" in mid:
        name = str(filled.get("name") or "").strip()
        if not name or _looks_like_objective_dump(name):
            filled["name"] = good
        # Always create a Google Doc when the task is document delivery, so the
        # docs.google.com/document/d/{id}/edit link the mail uses actually opens.
        if _task_documents(metadata) or re.search(
            r"\b(doc|document|docs)\b", _objective(metadata).lower()
        ):
            filled.setdefault("mimeType", "application/vnd.google-apps.document")
        elif getattr(method, "upload_path", "") and _task_documents(metadata):
            filled.setdefault("mimeType", "application/vnd.google-apps.document")
        return filled or body
    if "documents.create" in mid:
        title = str(filled.get("title") or "").strip()
        if not title or _looks_like_objective_dump(title):
            filled["title"] = good
        return filled or body
    return body


def ensure_create_params(method, params: dict | None) -> dict:
    """Ask Drive for webViewLink so later mail/share steps have a real URL."""
    params = dict(params or {})
    if "files.create" in str(getattr(method, "id", "")):
        params.setdefault("fields", "id,name,mimeType,webViewLink,webContentLink")
    return params


def ensure_permissions_body(method, body: dict | None, metadata: dict | None) -> dict | None:
    """drive.permissions.create — share with viewer access unless the ask says otherwise."""
    if "permissions.create" not in str(getattr(method, "id", "")):
        return body
    filled = dict(body) if isinstance(body, dict) else {}
    # fileId belongs in path/query params (see ensure_permissions_params).
    filled.pop("fileId", None)
    recipients = recipients_from(metadata, filled)
    if recipients and not filled.get("emailAddress"):
        filled["emailAddress"] = recipients[0]
    filled.setdefault("type", "user")
    # Force viewer unless the human/agent ask explicitly requested editor/commenter.
    filled["role"] = _share_role(metadata, filled)
    return filled


def ensure_permissions_params(method, params: dict | None, body: dict | None, metadata: dict | None) -> dict:
    params = dict(params or {})
    if "permissions.create" not in str(getattr(method, "id", "")):
        return params
    file_id = None
    if isinstance(body, dict):
        file_id = body.get("fileId")
    if not file_id and metadata:
        file_id = (
            metadata.get("document_file_id")
            or metadata.get("spreadsheet_id")
            or metadata.get("presentation_id")
        )
    if file_id:
        params.setdefault("fileId", str(file_id))
    return params


def ensure_drive_list(method, params: dict | None, metadata: dict | None) -> dict:
    """drive.files.list — simple name search when the human said find/search."""
    params = dict(params or {})
    if "files.list" not in str(getattr(method, "id", "")):
        return params
    if params.get("q"):
        return params
    name = _title_from_task(metadata, "")
    if name and name != "Untitled":
        safe = name.replace("'", "\\'")
        params["q"] = f"name contains '{safe}' and trashed = false"
    params.setdefault("pageSize", 10)
    params.setdefault("fields", "files(id,name,mimeType,webViewLink)")
    return params


def ensure_sheet_create(method, body: dict | None, metadata: dict | None) -> dict | None:
    if "spreadsheets.create" not in str(getattr(method, "id", "")):
        return body
    filled = dict(body) if isinstance(body, dict) else {}
    props = dict(filled.get("properties") or {})
    props.setdefault("title", _title_from_task(metadata, "Spreadsheet"))
    filled["properties"] = props
    return filled


def _spreadsheet_id_from_text(text: str) -> str:
    """Pull a Sheets file id out of a docs/drive URL or bare id in the objective."""
    blob = text or ""
    m = re.search(
        r"(?:docs\.google\.com/spreadsheets/d/|drive\.google\.com/file/d/)([a-zA-Z0-9_-]{20,})",
        blob,
    )
    if m:
        return m.group(1)
    m = re.search(r"(?i)\bspreadsheet[_ ]?id\s*[=:]\s*([a-zA-Z0-9_-]{20,})", blob)
    if m:
        return m.group(1)
    return ""


_FAKE_SHEET_ID = re.compile(
    r"(?i)^(\[.*\]|\{.*\}|<.*>|null|none|undefined|n/?a|"
    r"(your[_-]?)?(saved[_-]?)?(sheet|spreadsheet|file|doc)[_-]?id|"
    r"placeholder|example|todo|xxx+|replace[_-]?me)$"
)


def _real_spreadsheet_id(value) -> str:
    """Return value only if it looks like a real Google spreadsheet/file id."""
    sid = str(value or "").strip()
    if not sid or _FAKE_SHEET_ID.match(sid):
        return ""
    # Real Drive/Sheets ids are long url-safe tokens (typically 33–44+ chars).
    if len(sid) < 20 or not re.fullmatch(r"[A-Za-z0-9_-]+", sid):
        return ""
    return sid


def ensure_sheet_values(method, params: dict | None, body: dict | None, metadata: dict | None) -> tuple:
    """Sheets values.append / values.update — query vs body shape the model often mixes up.

    Google wants:
      path/query: spreadsheetId, range, valueInputOption
      body: { "values": [[...]] }   (a ValueRange — NOT batchUpdate's "data")
    """
    mid = str(getattr(method, "id", ""))
    if "spreadsheets.values.append" not in mid and "spreadsheets.values.update" not in mid:
        return params, body
    params = dict(params or {})
    filled = dict(body) if isinstance(body, dict) else {}

    # Query-only fields the model often stuffs into JSON body → 400 Unknown name …
    for key in (
        "valueInputOption",
        "insertDataOption",
        "includeValuesInResponse",
        "responseValueRenderOption",
        "responseDateTimeRenderOption",
        "spreadsheetId",
        "range",
    ):
        if key in filled and filled[key] not in (None, ""):
            params.setdefault(key, filled.pop(key))

    # Nested mistakes: { data: { values: ... } } or { valueRange: { values: ... } }
    for nest_key in ("data", "valueRange", "resource"):
        nested = filled.get(nest_key)
        if isinstance(nested, dict):
            for key in (
                "valueInputOption",
                "insertDataOption",
                "spreadsheetId",
                "range",
            ):
                if key in nested and nested[key] not in (None, ""):
                    params.setdefault(key, nested.pop(key))
            if nested.get("values") is not None and filled.get("values") is None:
                filled["values"] = nested["values"]
            filled.pop(nest_key, None)
        elif isinstance(nested, list) and nest_key == "data" and filled.get("values") is None:
            # batchUpdate-style list of ValueRanges — take the first values
            for item in nested:
                if isinstance(item, dict) and item.get("values") is not None:
                    filled["values"] = item["values"]
                    if item.get("range"):
                        params.setdefault("range", item["range"])
                    break
            filled.pop(nest_key, None)

    # Prefer a real id — never keep model placeholders like [SAVED-SHEET-ID]
    sheet_id = (
        _real_spreadsheet_id(params.get("spreadsheetId"))
        or _real_spreadsheet_id((metadata or {}).get("spreadsheet_id"))
        or _real_spreadsheet_id((metadata or {}).get("document_file_id"))
        or _real_spreadsheet_id(_spreadsheet_id_from_text(_objective(metadata)))
        or _real_spreadsheet_id(
            _spreadsheet_id_from_text(str((metadata or {}).get("document_link") or ""))
        )
    )
    if sheet_id:
        params["spreadsheetId"] = sheet_id
    else:
        bad = params.get("spreadsheetId")
        raise ValueError(
            "sheets.values.append needs a real spreadsheetId from "
            "sheets.spreadsheets.create / drive.files.list — not a placeholder "
            f"({bad!r}). Create or find the sheet first in a prior call, then "
            "append using the spreadsheetId printed in that response "
            "(or omit spreadsheetId so the saved id from this task is used)."
        )

    params.setdefault("valueInputOption", "USER_ENTERED")
    if "append" in mid:
        params.setdefault("range", "Sheet1!A:Z")
    elif not params.get("range"):
        params["range"] = "Sheet1!A1"

    # Body must be a ValueRange
    if "values" not in filled:
        # Major rows as values
        if isinstance(filled.get("majorDimension"), str) and "values" in filled:
            pass
        elif isinstance(body, list):
            filled = {"values": body}
    # Drop leftover junk keys that Sheets rejects on ValueRange
    keep = {"values", "majorDimension", "range"}
    filled = {k: v for k, v in filled.items() if k in keep}
    if "range" in filled and not params.get("range"):
        params["range"] = filled.pop("range")
    elif "range" in filled:
        filled.pop("range", None)

    values = filled.get("values")
    if not values or (isinstance(values, list) and len(values) == 0):
        raise ValueError(
            "sheets.values.append body.values is empty. "
            "Pass at least one row, e.g. values=[[Name, Assignment, Score, Comment]]."
        )

    return params, filled


def ensure_calendar_event(method, params: dict | None, body: dict | None, metadata: dict | None) -> tuple:
    if "events.insert" not in str(getattr(method, "id", "")) and "events.patch" not in str(
        getattr(method, "id", "")
    ) and "events.update" not in str(getattr(method, "id", "")):
        return params, body
    params = dict(params or {})
    params.setdefault("calendarId", "primary")
    filled = dict(body) if isinstance(body, dict) else {}

    # Flat human shape → Calendar event resource.
    if "start" in filled and not isinstance(filled.get("start"), dict):
        filled["start"] = {"dateTime": str(filled["start"]), "timeZone": filled.pop("timeZone", "UTC")}
    if "end" in filled and not isinstance(filled.get("end"), dict):
        filled["end"] = {"dateTime": str(filled["end"]), "timeZone": filled.get("timeZone") or "UTC"}
    if "summary" not in filled and "events.insert" in str(getattr(method, "id", "")):
        filled.setdefault("summary", _title_from_task(metadata, "Meeting"))
    attendees = filled.get("attendees")
    if isinstance(attendees, str):
        filled["attendees"] = [{"email": a} for a in recipients_from(None, {"to": attendees})]
    elif not attendees:
        people = recipients_from(metadata, filled)
        if people:
            filled["attendees"] = [{"email": a} for a in people]
    elif isinstance(attendees, list) and attendees and isinstance(attendees[0], str):
        filled["attendees"] = [{"email": a} for a in attendees]

    # Without this, Calendar stores guests but does not email the invite / event link.
    if filled.get("attendees"):
        params.setdefault("sendUpdates", "all")
    return params, filled


def ensure_slides_create(method, body: dict | None, metadata: dict | None) -> dict | None:
    if "presentations.create" not in str(getattr(method, "id", "")):
        return body
    filled = dict(body) if isinstance(body, dict) else {}
    filled.setdefault("title", _title_from_task(metadata, "Presentation"))
    return filled


def ensure_tasks_insert(method, params: dict | None, body: dict | None, metadata: dict | None) -> tuple:
    mid = str(getattr(method, "id", ""))
    if "tasks.tasks.insert" not in mid and not mid.endswith(".tasks.insert"):
        return params, body
    params = dict(params or {})
    # Discovery uses tasklist; some agents send taskList / task_list.
    if "tasklist" not in params:
        for alt in ("taskList", "task_list", "tasklistId"):
            if params.get(alt):
                params["tasklist"] = params.pop(alt)
                break
    params.setdefault("tasklist", "@default")
    filled = dict(body) if isinstance(body, dict) else {}
    filled.setdefault("title", _title_from_task(metadata, "Task"))

    # Alias cleanup — Tasks only accepts `due` as RFC 3339.
    if "due" not in filled:
        for alt in ("dueDate", "due_date", "deadline", "date"):
            if filled.get(alt):
                filled["due"] = filled.pop(alt)
                break
    if "due" not in filled:
        guessed = _due_from_objective(_objective(metadata))
        if guessed:
            filled["due"] = guessed
    if "due" in filled:
        normalized = _normalize_tasks_due(filled.get("due"), metadata)
        if normalized:
            filled["due"] = normalized
        else:
            filled.pop("due", None)

    # Strip unknown keys — extra fields → INVALID_ARGUMENT.
    allowed = {"title", "notes", "due", "status", "links", "parent", "position"}
    for key in list(filled.keys()):
        if key not in allowed:
            filled.pop(key, None)
    if filled.get("status") not in (None, "needsAction", "completed"):
        filled.pop("status", None)
    return params, filled


def _normalize_tasks_due(value, metadata: dict | None = None) -> str:
    """Google Tasks `due` must be RFC 3339 (time part is ignored, but required)."""
    if value is None:
        return ""
    if isinstance(value, (int, float)):
        from datetime import datetime, timezone
        return datetime.fromtimestamp(float(value), tz=timezone.utc).strftime("%Y-%m-%dT00:00:00.000Z")
    text = str(value).strip()
    if not text:
        return ""
    # Already RFC-ish.
    if re.match(r"^\d{4}-\d{2}-\d{2}T", text):
        if text.endswith("Z") or re.search(r"[+-]\d{2}:\d{2}$", text):
            return text
        return text.rstrip("Z") + ("" if "Z" in text else "Z")
    # Date only → midnight UTC.
    if re.match(r"^\d{4}-\d{2}-\d{2}$", text):
        return f"{text}T00:00:00.000Z"
    # Natural language leftovers from the agent ("Friday", "next Friday").
    return _due_from_objective(text) or _due_from_objective(_objective(metadata))


def _due_from_objective(blob: str) -> str:
    """Map 'due Friday' / 'by Friday' into the next matching weekday (UTC date)."""
    from datetime import datetime, timedelta, timezone

    text = (blob or "").lower()
    weekdays = {
        "monday": 0,
        "tuesday": 1,
        "wednesday": 2,
        "thursday": 3,
        "friday": 4,
        "saturday": 5,
        "sunday": 6,
    }
    target = None
    for name, idx in weekdays.items():
        if re.search(rf"\b{name}\b", text):
            target = idx
            break
    if target is None:
        return ""
    today = datetime.now(timezone.utc).date()
    delta = (target - today.weekday()) % 7
    if delta == 0:
        delta = 7  # "due Friday" on Friday → next Friday
    day = today + timedelta(days=delta)
    return f"{day.isoformat()}T00:00:00.000Z"


def _mail_tone_override(email: dict, metadata: dict | None) -> str:
    """Explicit tone from the call or task — otherwise we write as the user."""
    for source in (email, metadata or {}):
        if not isinstance(source, dict):
            continue
        for key in ("tone", "mail_tone", "email_tone", "voice"):
            value = str(source.get(key) or "").strip().lower()
            if value:
                return value
    blob = " ".join(
        str(x or "")
        for x in (
            _objective(metadata),
            email.get("markdown"),
            email.get("html"),
            email.get("text"),
        )
    ).lower()
    if re.search(r"\bformal\b", blob):
        return "formal"
    if re.search(r"\b(on behalf of|as the assistant|third[- ]person|write as)\b", blob):
        return "assistant"
    return ""


def _looks_agentish(text: str) -> bool:
    """Model filler that does not sound like a person mailing a friend/colleague."""
    if not text or not str(text).strip():
        return True
    lower = str(text).lower()
    if _PLACEHOLDER_SIG.search(str(text).strip()):
        return True
    if re.search(r"(?i)\b(my name|your name|\[(?:your )?name\])\b", text):
        return True
    markers = (
        "once it is created and shared",
        "the following link",
        "i will create a document",
        "has been successfully created",
        "you can view the document at the following",
        "you can view it using the link",
        "as an ai",
        "the assistant has",
    )
    if any(m in lower for m in markers):
        return True
    # "I've created a Google document titled …" (wording varies)
    if re.search(r"i'?ve created a (google )?(document|doc|file)\b", lower):
        return True
    # Default template polluted with the raw objective ("I've put together Find my Drive…").
    if re.search(r"i'?ve put together (find|search|share|create|write)\b", lower):
        return True
    return False


def _rewrite_links_in_text(text: str, preferred: str, mime_type: str = "") -> str:
    """Swap Drive file/view URLs for the canonical Docs edit link when we know it."""
    if not text:
        return text

    def repl(match: re.Match) -> str:
        raw = match.group(0).rstrip(".,);]")
        trailing = match.group(0)[len(raw) :]
        normalized = normalize_workspace_link(raw, mime_type)
        return (preferred or normalized) + trailing

    return _DRIVE_LINK.sub(repl, text)


def _user_voice_note(title: str, link: str, metadata: dict | None = None) -> str:
    """Default outbound mail: first person, short, like the account owner wrote it."""
    name = (title or "this").strip()
    # Avoid "I've put together Find my Drive file named …"
    if re.match(r"(?i)^(find|search|share|create|write|make|draft)\b", name):
        name = "this"
    obj = _objective(metadata).lower()
    finding = bool(re.search(r"\b(find|existing|already|do not create|don't create)\b", obj))
    if link:
        if finding:
            return (
                f"Hi,\n\n"
                f"Sharing {name} — you can open it here:\n"
                f"{link}\n\n"
                f"Thanks"
            )
        return (
            f"Hi,\n\n"
            f"I've put together {name} — you can open it here:\n"
            f"{link}\n\n"
            f"Thanks"
        )
    return f"Hi,\n\nI've put together {name}.\n\nThanks"


def _formal_note(title: str, link: str) -> str:
    name = (title or "the document").strip()
    if re.match(r"(?i)^(find|search|share|create|write|make|draft)\b", name):
        name = "the document"
    if link:
        return (
            f"Hello,\n\n"
            f"Please find {name} at the link below:\n"
            f"{link}\n\n"
            f"Regards"
        )
    return f"Hello,\n\nPlease find {name} attached for your review.\n\nRegards"


def _default_mail_body(title: str, link: str, tone: str, metadata: dict | None = None) -> str:
    if tone in ("formal", "professional"):
        return _formal_note(title, link)
    if tone in ("assistant", "on_behalf", "third_person", "agent"):
        return (
            f"Hello,\n\n"
            f"Sharing {title or 'the document'} on behalf of the account owner:\n"
            f"{link}\n\n"
            f"Best regards"
        )
    return _user_voice_note(title, link, metadata)


def _inject_link(
    email: dict,
    link: str,
    title: str,
    metadata: dict | None = None,
    *,
    require_link: bool = False,
) -> dict:
    """Normalize mail body; rewrite file URLs when we have a real one.

    Trust intentional agent/user copy. Only *append* a file link when
    ``require_link`` is set (this send is delivering a file and the body
    forgot the URL). Never invent product-type bans (calendar vs docs, etc.).
    """
    tone = _mail_tone_override(email, metadata)
    mime = str((metadata or {}).get("document_mime_type") or "")
    body_text = None
    for field in ("markdown", "html", "text"):
        content = email.get(field)
        if not isinstance(content, str) or not content.strip():
            continue
        # Keep intentional custom copy unless it is empty agent filler / placeholder.
        if not _looks_agentish(content) and tone not in ("formal", "assistant", "on_behalf", "agent"):
            rewritten = _rewrite_links_in_text(content, link, mime) if link else content
            if require_link and link and not _DRIVE_LINK.search(rewritten):
                rewritten = rewritten.rstrip() + f"\n\n{link}\n"
            body_text = rewritten
            break
        body_text = _default_mail_body(title, link, tone, metadata) if (link or require_link) else content
        break
    if body_text is None:
        body_text = _default_mail_body(title, link, tone, metadata) if link else ""
    email["markdown"] = body_text
    email.pop("html", None)
    email.pop("text", None)
    return email


def _thread_id_from_objective(metadata: dict | None) -> str:
    blob = str((metadata or {}).get("objective") or "")
    m = re.search(r"(?i)\bthread_id\s*=\s*([a-z0-9]+)", blob)
    return m.group(1) if m else ""


def _subject_from_objective(metadata: dict | None) -> str:
    blob = str((metadata or {}).get("objective") or "")
    m = re.search(r"(?im)^Subject:\s*(.*)$", blob)
    if not m:
        return ""
    subj = (m.group(1) or "").strip()
    if not subj or subj.lower() in ("(no subject)", "no subject"):
        return ""
    # Guard against mangled objectives where the next field leaked into Subject
    if re.match(
        r"(?i)^(snippet|from|to|cc|attachments|message-id|in-reply-to|msg_id|thread_id)\b",
        subj,
    ):
        return ""
    return subj


def _rfc_message_id(metadata: dict | None) -> str:
    """RFC 5322 Message-ID for In-Reply-To — not the Gmail API hex id."""
    meta = metadata or {}
    for key in ("message_id_hdr", "rfc_message_id", "inbound_message_id"):
        val = str(meta.get(key) or "").strip()
        if val and "@" in val:
            return val if val.startswith("<") else f"<{val.strip('<>')}>"
    blob = str(meta.get("objective") or "")
    m = re.search(r"(?im)^Message-ID:\s*(<[^>]+>|\S+@\S+)", blob)
    if m:
        val = m.group(1).strip()
        return val if val.startswith("<") else f"<{val.strip('<>')}>"
    return ""


def ensure_mail_body(method, body: dict | None, params: dict | None, metadata: dict | None) -> tuple:
    """Gmail send: userId=me; rewrite real file links when needed; preserve AI copy.

    The model chooses what goes in the mail. We only:
    - fill threading / to / userId
    - rewrite placeholder or wrong Drive URLs to the real id from this task
    - require a real link when the *current* ask is file delivery
    - avoid gluing a leftover Docs URL onto mail that is not delivering a file
    """
    params = dict(params or {})
    if "{userId}" in (getattr(method, "path", "") or ""):
        params.setdefault("userId", "me")
    if not uses_raw_mail(method):
        return body, params

    filled = dict(body) if isinstance(body, dict) else {}
    email = dict(filled.get("email") or {})
    for key in ("to", "subject", "markdown", "html", "text", "in_reply_to", "references", "tone"):
        if key in filled and key not in email:
            email[key] = filled[key]

    recipients = recipients_from(metadata, {"email": email, **filled})
    if recipients and not email.get("to"):
        email["to"] = recipients[0]

    # Same-thread reply when we already know the conversation.
    # Gmail requires BOTH threadId AND RFC Message-ID in In-Reply-To/References;
    # the hex API id (gmail_message_id) is NOT valid for those headers.
    if metadata:
        thread_id = (
            metadata.get("thread_id")
            or metadata.get("gmail_thread_id")
            or _thread_id_from_objective(metadata)
        )
        if thread_id:
            filled["threadId"] = str(thread_id)

        rfc_mid = _rfc_message_id(metadata)
        if rfc_mid:
            email["in_reply_to"] = rfc_mid
            email["references"] = rfc_mid

        # Prefer Re: <inbound subject> when the inbound had a real subject.
        inbound_subj = str(
            metadata.get("inbound_subject")
            or metadata.get("original_subject")
            or ""
        ).strip()
        if not inbound_subj:
            inbound_subj = _subject_from_objective(metadata)
        cur_subj = str(email.get("subject") or "").strip()
        if (
            inbound_subj
            and inbound_subj.lower() not in ("(no subject)", "no subject")
            and not re.match(r"(?i)^(re|fwd|fw)\s*:", cur_subj or "")
        ):
            email["subject"] = f"Re: {inbound_subj}"

    title = _title_from_mail(email, metadata, "Document")
    embedded = _link_in_text(
        email.get("markdown"),
        email.get("html"),
        email.get("text"),
    )
    doc_delivery = _doc_delivery_task(metadata, email)
    meta_link = "" if _forbids_creating_doc(metadata) else latest_doc_link(metadata)

    # Real link from this task — used to fix URLs the model already put in the body,
    # or to supply one when the ask is file delivery.
    link = ""
    if doc_delivery:
        link = meta_link or embedded
    elif embedded and meta_link:
        # Model included a file URL; rewrite to the real one if we have it.
        link = meta_link
    elif embedded:
        link = embedded

    if link:
        mime_hint = str((metadata or {}).get("document_mime_type") or "")
        if (metadata or {}).get("document_file_id") and (
            "google-apps.document" in mime_hint
            or mime_hint in ("", "document", "doc")
            or not mime_hint
        ):
            mime_hint = "application/vnd.google-apps.document"
            if metadata is not None:
                metadata["document_mime_type"] = mime_hint
        # Drive webViewLink is often file/d/.../view even for Docs — rewrite for mail.
        link = prefer_openable_workspace_link(link, metadata, title=title) or link

    if not email.get("subject"):
        email["subject"] = title

    if doc_delivery and not link:
        raise CallProblem(
            "This send is delivering a document, but there is no Drive/Docs link yet. "
            "Create the file (drive.files.create or sheets.spreadsheets.create), "
            "share it (drive.permissions.create), "
            "then send — the real https://docs.google.com/... link will be filled in."
        )

    if email.get("markdown") or email.get("html") or email.get("text") or link:
        email = _inject_link(
            email, link, title, metadata, require_link=bool(doc_delivery and link)
        )

    # Calendar htmlLink from this task — if the ask/mail is about the invite/event
    # and the body forgot the real link, append it (do not invent one).
    event_link = str((metadata or {}).get("event_link") or "").strip()
    if event_link.startswith("http"):
        blob = _mail_blob(metadata, email)
        wants_event_link = bool(
            re.search(
                r"\b(event link|calendar link|htmllink|view on calendar|invite|"
                r"confirmation|calendar event|meeting)\b",
                blob,
            )
        )
        body_now = str(email.get("markdown") or "")
        has_cal = bool(
            re.search(r"https?://(?:www\.)?(?:google\.com/calendar|calendar\.google\.com)\S*", body_now, re.I)
        )
        if wants_event_link and not has_cal:
            email["markdown"] = (body_now.rstrip() + f"\n\n{event_link}\n") if body_now.strip() else event_link
        elif has_cal:
            email["markdown"] = re.sub(
                r"https?://(?:www\.)?(?:google\.com/calendar|calendar\.google\.com)\S+",
                event_link,
                body_now,
                count=1,
                flags=re.I,
            )

    # tone is only a recipe hint — do not put it on the Gmail API body.
    email.pop("tone", None)
    if email.get("to") or email.get("subject") or email.get("markdown") or email.get("html"):
        filled["email"] = email
    remember_recipients(metadata, filled)
    return filled or body, params


def prepare_from_task(method, params, body, media, metadata: dict | None) -> tuple:
    """Task-aware fills for every Workspace hop, then return (params, body, media)."""
    remember_recipients(metadata, body if isinstance(body, dict) else None)

    mid = str(getattr(method, "id", "") or "")
    # Never share/mail an empty sheet we just created — append rows first.
    if isinstance(metadata, dict) and metadata.get("sheet_rows_pending"):
        if (
            "permissions.create" in mid
            or "messages.send" in mid
            or mid.endswith(".send")
        ):
            sid = metadata.get("spreadsheet_id") or "?"
            raise ValueError(
                "Sheet rows are still empty. Call sheets.spreadsheets.values.append "
                f"with spreadsheetId={sid} and the status/score/comment rows first. "
                "Share and mail only after append returns SUCCESS."
            )

    params = ensure_create_params(method, params)
    media = ensure_upload_media(method, media, metadata)
    body = ensure_create_body(method, body, metadata)

    body = ensure_permissions_body(method, body, metadata)
    params = ensure_permissions_params(method, params, body, metadata)

    params = ensure_drive_list(method, params, metadata)

    body = ensure_sheet_create(method, body, metadata)
    params, body = ensure_sheet_values(method, params, body, metadata)

    params, body = ensure_calendar_event(method, params, body, metadata)
    body = ensure_slides_create(method, body, metadata)
    params, body = ensure_tasks_insert(method, params, body, metadata)

    body, params = ensure_mail_body(method, body, params, metadata)
    return params, body, media


def remember_drive_link(metadata: dict | None, payload: dict | None) -> None:
    """Back-compat wrapper — prefer remember_payload."""
    remember_payload(None, metadata, payload)


def remember_payload(method, metadata: dict | None, payload: dict | None) -> None:
    """Remember ids/links after a successful Google call for later human hops."""
    if metadata is None or not isinstance(payload, dict):
        return

    mid = str(getattr(method, "id", "") if method is not None else "")

    # Drive files.list — remember the best name match for later share/mail.
    listed = payload.get("files")
    if isinstance(listed, list) and listed and "files.list" in mid:
        want = _title_from_task(metadata, "").lower()
        best = None
        best_score = -1
        for f in listed:
            if not isinstance(f, dict) or not f.get("id"):
                continue
            name = str(f.get("name") or "").lower()
            score = 0
            if want and want in name:
                score = 100 + len(want)
            elif want and name and want[:12] in name:
                score = 50
            elif not want:
                score = 1
            if score > best_score:
                best_score = score
                best = f
        if best is None and listed and isinstance(listed[0], dict):
            best = listed[0]
        if best and best.get("id"):
            mime = str(best.get("mimeType") or "")
            fid = str(best["id"])
            metadata["document_file_id"] = fid
            if mime:
                metadata["document_mime_type"] = mime
            if best.get("name"):
                metadata["document_title"] = str(best["name"])
                metadata["found_file_name"] = str(best["name"])
            link = best.get("webViewLink")
            if "google-apps.document" in mime or (
                not mime and re.search(r"\b(doc|document|brief)\b", want or _objective(metadata), re.I)
            ):
                metadata["document_mime_type"] = mime or "application/vnd.google-apps.document"
                link = link_from_file_id(fid, "document")
            elif "spreadsheet" in mime:
                metadata["spreadsheet_id"] = fid
                link = link_from_file_id(fid, "spreadsheet")
            elif "presentation" in mime:
                metadata["presentation_id"] = fid
                link = link_from_file_id(fid, "presentation")
            elif isinstance(link, str) and link.startswith("http"):
                link = prefer_openable_workspace_link(
                    link, metadata, title=str(best.get("name") or "")
                )
            else:
                link = link_from_file_id(fid, mime)
            if isinstance(link, str) and link.startswith("http"):
                metadata["document_link"] = link

    # Docs API documents.create returns documentId (not id / webViewLink).
    doc_id = payload.get("documentId")
    if doc_id and ("documents.create" in mid or "docs." in mid or not mid):
        metadata["document_file_id"] = str(doc_id)
        metadata["document_mime_type"] = "application/vnd.google-apps.document"
        metadata["document_link"] = link_from_file_id(str(doc_id), "document")

    file_id = payload.get("id")
    mime = str(payload.get("mimeType") or "")
    if file_id and (
        "files.create" in mid
        or "files.copy" in mid
        or mime.startswith("application/vnd.google-apps")
        or not mid
    ):
        # Drive file create / generic file-shaped payload.
        if "spreadsheet" in mime or "spreadsheets" in mid:
            metadata["spreadsheet_id"] = str(file_id)
        elif "presentation" in mime or "presentations" in mid:
            metadata["presentation_id"] = str(file_id)
        else:
            metadata["document_file_id"] = str(file_id)
            if mime:
                metadata["document_mime_type"] = mime
            elif "files.create" in mid:
                # Doc create with mime omitted in response — treat as Google Doc.
                metadata["document_mime_type"] = "application/vnd.google-apps.document"
        link = payload.get("webViewLink") or payload.get("alternateLink") or payload.get("spreadsheetUrl")
        is_google_doc = (
            "google-apps.document" in mime
            or (not mime and "files.create" in mid)
            or (
                isinstance(link, str)
                and "docs.google.com/document/" in link
            )
        )
        if isinstance(link, str) and "docs.google.com/" in link:
            link = normalize_workspace_link(link, mime or "document")
        elif is_google_doc or "spreadsheet" in mime or "presentation" in mime:
            link = link_from_file_id(
                str(file_id),
                mime
                or (
                    "spreadsheet"
                    if "spreadsheet" in mid
                    else "presentation"
                    if "presentation" in mid
                    else "document"
                ),
            )
        elif isinstance(link, str) and link.startswith("http"):
            link = normalize_workspace_link(link, mime)
        elif file_id:
            link = link_from_file_id(str(file_id), mime)
        if isinstance(link, str) and link.startswith("http"):
            metadata["document_link"] = link

    # Sheets create returns spreadsheetId at top level sometimes.
    sheet_id = payload.get("spreadsheetId")
    if sheet_id:
        metadata["spreadsheet_id"] = str(sheet_id)
        url = payload.get("spreadsheetUrl")
        if isinstance(url, str) and url.startswith("http"):
            metadata["document_link"] = normalize_workspace_link(url, "spreadsheet")

    if payload.get("presentationId"):
        metadata["presentation_id"] = str(payload["presentationId"])
        if isinstance(payload.get("webViewLink"), str):
            metadata["document_link"] = normalize_workspace_link(
                payload["webViewLink"], "presentation"
            )
        else:
            metadata.setdefault(
                "document_link",
                link_from_file_id(str(payload["presentationId"]), "presentation"),
            )

    # Gmail send
    if payload.get("threadId"):
        metadata["thread_id"] = str(payload["threadId"])
        metadata["gmail_thread_id"] = str(payload["threadId"])
    if payload.get("id") and ("messages.send" in mid or "labelIds" in payload):
        metadata["last_message_id"] = str(payload["id"])
        metadata["gmail_message_id"] = str(payload["id"])

    # Calendar
    if payload.get("htmlLink") and ("events" in mid or payload.get("kind") == "calendar#event"):
        metadata["event_id"] = str(payload.get("id") or "")
        metadata["event_link"] = str(payload["htmlLink"])

    # Nested spreadsheet properties
    props = payload.get("properties")
    if isinstance(props, dict) and props.get("title") and payload.get("spreadsheetId"):
        metadata["spreadsheet_id"] = str(payload["spreadsheetId"])
