"""One way to reach SearXNG.

Some instances disable the JSON API (403). The HTML page is always there, so the
agent keeps its ability to look things up either way.
"""
from __future__ import annotations

import html
import os
import re

_RESULT = re.compile(r'<article class="result[^"]*".*?</article>', re.S)
_TITLE = re.compile(r"<h3>\s*<a[^>]*href=\"([^\"]+)\"[^>]*>(.*?)</a>", re.S)
_SNIPPET = re.compile(r'<p class="content">(.*?)</p>', re.S)


def _text(raw: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", raw or "")).strip()


def _parse_html(page: str, limit: int) -> list[dict]:
    out = []
    for block in _RESULT.findall(page or ""):
        title = _TITLE.search(block)
        if not title:
            continue
        snippet = _SNIPPET.search(block)
        out.append({
            "url": html.unescape(title.group(1)),
            "title": _text(title.group(2)),
            "content": _text(snippet.group(1)) if snippet else "",
        })
        if len(out) >= limit:
            break
    return out


def search(query: str, limit: int = 4) -> tuple[list[dict], str]:
    """Return (results, error). An empty error means the search itself worked."""
    import httpx

    base = os.environ.get("SEARXNG_URL", "http://localhost:8888").rstrip("/")
    url = f"{base}/search"
    headers = {"User-Agent": "Mozilla/5.0 (compatible; ProjectAgent/1.0)"}

    try:
        res = httpx.get(url, params={"q": query, "format": "json"}, timeout=15, headers=headers)
        if res.status_code == 200 and "json" in (res.headers.get("content-type") or ""):
            results = (res.json() or {}).get("results") or []
            if results:
                return results[:limit], ""
    except Exception:
        pass

    try:
        res = httpx.get(url, params={"q": query}, timeout=20, headers=headers)
    except Exception as e:
        return [], f"Search engine unreachable at {base}: {e}"
    if res.status_code != 200:
        return [], f"Search engine returned {res.status_code} at {base}."

    results = _parse_html(res.text, limit)
    if not results:
        return [], "Search engine returned a page with no readable results."
    return results, ""
