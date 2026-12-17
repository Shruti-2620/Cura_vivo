"""Turn a spec method plus arguments into an HTTP request.

Pure: no credentials, no network, no database, no vendor sugar. The url comes
from the spec's own path template. Provider-specific prep (Gmail raw, Drive
mimeType, …) belongs in plugins/capabilities/<vendor>/.
"""
from __future__ import annotations

import hashlib
import json
import re
import uuid
from dataclasses import dataclass, field

from plugins.capabilities.richtext import md_to_html

_ID_FIELD = re.compile(r"(?i)(^id$|Id$|^name$|link$|url$|^status$|^state$)")


@dataclass
class Request:
    http_method: str
    url: str
    query: dict = field(default_factory=dict)
    headers: dict = field(default_factory=dict)
    json_body: dict | None = None
    content: bytes | None = None


class CallProblem(Exception):
    """Something the agent can fix by changing one argument."""


def fill_path(template: str, params: dict) -> tuple[str, set]:
    """Substitute {var} and {+var} out of params. Returns (path, names used)."""
    used = set()

    def swap(match):
        name = match.group(1).lstrip("+")
        if name not in params or params[name] in (None, ""):
            raise CallProblem(f"the path needs '{name}' and it was not given")
        used.add(name)
        value = str(params[name])
        # A reserved-expansion segment may legitimately contain slashes.
        return value if match.group(1).startswith("+") else _quote(value)

    path = re.sub(r"\{(\+?[^}]+)\}", swap, template or "")
    return path, used


def _quote(value: str) -> str:
    from urllib.parse import quote

    return quote(value, safe="")


def missing_required(method, params: dict, body: dict | None) -> list:
    """Named before any HTTP happens, so a 400 never has to teach this."""
    given = set(params or {})
    if method.kind == "request":
        # The batch wrapper carries the path arguments; the kind carries the body.
        return [name for name in method.required if name not in given]
    return [name for name in method.required if name not in given]


def _media_bytes(media: dict) -> tuple[bytes, str]:
    content = media.get("content")
    if content is None:
        raise CallProblem("media needs 'content'")
    mime = str(media.get("mime_type") or "")
    if str(media.get("convert_from") or "").lower() in ("markdown", "md"):
        content = md_to_html(content)
        mime = mime or "text/html"
    if isinstance(content, bytes):
        return content, mime or "application/octet-stream"
    return str(content).encode("utf-8"), mime or "text/plain"


def _multipart(metadata: dict, payload: bytes, mime: str) -> tuple[bytes, str]:
    boundary = f"agent-{uuid.uuid4().hex}"
    head = (
        f"--{boundary}\r\n"
        "Content-Type: application/json; charset=UTF-8\r\n\r\n"
        f"{json.dumps(metadata or {})}\r\n"
        f"--{boundary}\r\n"
        f"Content-Type: {mime}\r\n\r\n"
    ).encode("utf-8")
    tail = f"\r\n--{boundary}--\r\n".encode("utf-8")
    return head + payload + tail, f"multipart/related; boundary={boundary}"


def build_request(method, params: dict | None = None, body: dict | None = None, media: dict | None = None) -> Request:
    params = dict(params or {})
    body = dict(body or {}) if isinstance(body, dict) else body

    missing = missing_required(method, params, body)
    if missing:
        raise CallProblem(
            f"{method.id} needs {', '.join(missing)}. "
            f"Known arguments: {', '.join(method.required + method.optional) or 'none'}"
        )

    if method.kind == "request":
        # Editing has no method of its own: wrap the kind in its parent batch call.
        kind = method.id.split("#", 1)[1]
        body = {"requests": [{kind: body or {}}]}

    if media:
        if not method.upload_path:
            raise CallProblem(f"{method.id} does not accept an upload")
        payload, mime = _media_bytes(media)
        path, used = fill_path(method.upload_path, params)
        content, content_type = _multipart(body or {}, payload, mime)
        query = {k: v for k, v in params.items() if k not in used}
        query.setdefault("uploadType", "multipart")
        return Request(
            http_method=method.http_method,
            url=path if path.startswith("http") else _join(method.base_url, path),
            query=query,
            headers={"Content-Type": content_type},
            content=content,
        )

    path, used = fill_path(method.path, params)
    return Request(
        http_method=method.http_method,
        url=_join(method.base_url, path),
        query={k: v for k, v in params.items() if k not in used},
        headers={"Content-Type": "application/json"} if body else {},
        json_body=body or None,
    )


def _join(base: str, path: str) -> str:
    if path.startswith("http"):
        return path
    return f"{(base or '').rstrip('/')}/{(path or '').lstrip('/')}"


def surface_fields(payload, depth: int = 2) -> list:
    """Ids, links and statuses out of the real response, wherever they sit."""
    found: list[str] = []

    def walk(node, level, prefix=""):
        if level > depth or len(found) >= 8:
            return
        if isinstance(node, dict):
            for key, value in node.items():
                label = f"{prefix}{key}"
                if isinstance(value, (str, int, float)) and _ID_FIELD.search(str(key)):
                    text = str(value)
                    if text and len(text) < 400:
                        found.append(f"{label}={text}")
                elif isinstance(value, (dict, list)):
                    walk(value, level + 1, f"{label}.")
        elif isinstance(node, list):
            for item in node[:3]:
                walk(item, level + 1, prefix)

    walk(payload, 0)
    return found


def call_signature(provider: str, method_id: str, params, body, media) -> str:
    """Same write, same signature — so a run cannot send two of something."""
    media_mark = ""
    if isinstance(media, dict):
        content = media.get("content")
        raw = content.encode("utf-8", "ignore") if isinstance(content, str) else (content or b"")
        media_mark = hashlib.sha1(raw).hexdigest()[:12]
    blob = json.dumps(
        [provider, method_id, params or {}, body or {}, media_mark],
        sort_keys=True,
        default=str,
    )
    return hashlib.sha1(blob.encode("utf-8")).hexdigest()[:20]
