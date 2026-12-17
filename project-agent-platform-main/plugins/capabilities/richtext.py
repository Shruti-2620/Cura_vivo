"""Markdown to HTML, shared by the capability tools and the Python sandbox.

The sandbox embeds this function's source, so it must stay self-contained:
imports live inside the body and it must not reference module globals.
"""
from __future__ import annotations


def md_to_html(text):
    """Markdown -> HTML. A store that renders rich text shows headings and lists;
    raw markdown shows # and * to the reader. Pure text conversion, no provider in it."""
    import html as _html
    import re as _re

    def _inline(chunk):
        chunk = _html.escape(chunk)
        chunk = _re.sub(r"\[([^\]]+)\]\((https?://[^\s)]+)\)", r'<a href="\2">\1</a>', chunk)
        chunk = _re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", chunk)
        chunk = _re.sub(r"(?<![\*\w])\*(?!\s)(.+?)\*", r"<em>\1</em>", chunk)
        chunk = _re.sub(r"`(.+?)`", r"<code>\1</code>", chunk)
        return chunk

    out = []
    list_kind = None

    def _close():
        nonlocal list_kind
        if list_kind:
            out.append("</ul>" if list_kind == "ul" else "</ol>")
            list_kind = None

    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line:
            _close()
            continue
        heading = _re.match(r"^(#{1,6})\s+(.*)$", line)
        if heading:
            _close()
            level = len(heading.group(1))
            out.append(f"<h{level}>{_inline(heading.group(2))}</h{level}>")
            continue
        bullet = _re.match(r"^[-*+]\s+(.*)$", line)
        if bullet:
            if list_kind != "ul":
                _close()
                out.append("<ul>")
                list_kind = "ul"
            out.append(f"<li>{_inline(bullet.group(1))}</li>")
            continue
        numbered = _re.match(r"^\d+[.)]\s+(.*)$", line)
        if numbered:
            if list_kind != "ol":
                _close()
                out.append("<ol>")
                list_kind = "ol"
            out.append(f"<li>{_inline(numbered.group(1))}</li>")
            continue
        if _re.match(r"^(-{3,}|_{3,}|\*{3,})$", line):
            _close()
            out.append("<hr>")
            continue
        _close()
        out.append(f"<p>{_inline(line)}</p>")
    _close()
    return "<html><body>" + "\n".join(out) + "</body></html>"


def sandbox_source() -> str:
    """The md_to_html definition as text, for injection into the sandbox preamble."""
    import inspect

    return inspect.getsource(md_to_html)
