"""Google discovery Rest URLs and search aliases — data for this vendor only."""
from __future__ import annotations

import re

DISCOVERY_REST = {
    "drive": "https://www.googleapis.com/discovery/v1/apis/drive/v3/rest",
    "gmail": "https://www.googleapis.com/discovery/v1/apis/gmail/v1/rest",
    "calendar": "https://www.googleapis.com/discovery/v1/apis/calendar/v3/rest",
    "sheets": "https://www.googleapis.com/discovery/v1/apis/sheets/v4/rest",
    "docs": "https://www.googleapis.com/discovery/v1/apis/docs/v1/rest",
    "slides": "https://www.googleapis.com/discovery/v1/apis/slides/v1/rest",
    "tasks": "https://www.googleapis.com/discovery/v1/apis/tasks/v1/rest",
    "people": "https://www.googleapis.com/discovery/v1/apis/people/v1/rest",
}

DEFAULT_PREFERRED = tuple(DISCOVERY_REST.keys())

SEARCH_ALIASES = {
    "document": ("docs", "files", "drive", "document"),
    "documents": ("docs", "files", "drive", "document"),
    "doc": ("docs", "files", "drive"),
    "file": ("files", "drive"),
    "email": ("gmail", "messages", "mail", "send"),
    "mail": ("gmail", "messages", "send"),
    "message": ("gmail", "messages", "send"),
    "spreadsheet": ("sheets", "spreadsheets", "values"),
    "sheet": ("sheets", "spreadsheets", "values"),
    "calendar": ("calendar", "events"),
    "event": ("calendar", "events"),
    "slide": ("slides", "presentations"),
    "presentation": ("slides", "presentations"),
    "task": ("tasks",),
    "share": ("permissions", "permission", "share"),
}

_STOP = {
    "the", "a", "an", "and", "or", "to", "of", "for", "in", "on", "with",
    "this", "that", "it", "its", "from", "into", "please", "should", "will",
    "request", "response", "api", "method", "resource", "google", "using",
}


def expand_goal_tokens(goal: str) -> set[str]:
    """Extra tokens from Google product aliases so search hits drive/gmail/docs ids."""
    raw = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", str(goal or ""))
    out: set[str] = set()
    for piece in re.split(r"[^A-Za-z0-9]+", raw.lower()):
        if len(piece) <= 2 or piece in _STOP:
            continue
        out.add(piece)
        if piece.endswith("s") and len(piece) > 3:
            out.add(piece[:-1])
        for alias in SEARCH_ALIASES.get(piece, ()):
            out.add(alias)
    return out
