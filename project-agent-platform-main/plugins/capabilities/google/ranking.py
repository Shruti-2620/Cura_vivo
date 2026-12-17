"""Google-specific goal ranking across Workspace apps."""
from __future__ import annotations


def adjust_score(
    method,
    wanted: set[str],
    verbs: set[str],
    blob: str,
    score: float,
) -> float:
    """Bump/penalize a generic score for Workspace method ids."""
    mid = method.id
    leaf = mid.rsplit(".", 1)[-1]
    action = leaf.split("#", 1)[0].lower()
    kind_action = leaf.split("#", 1)[-1].lower() if "#" in leaf else ""
    kind_token = mid.split("#", 1)[-1] if "#" in mid else ""

    if kind_token:
        if "insert" in verbs and "text" in wanted and kind_token.lower() == "inserttext":
            score += 12.0

    wants_body = bool(wanted & {"content", "body", "markdown", "text", "write"})
    creating = bool(verbs & {"create", "make", "new", "draft", "write"})
    if creating:
        if method.kind == "method" and action == "create":
            score += 8.0
            if wanted & {"document", "documents", "docs", "doc"}:
                if mid.startswith("drive.files.create") and wants_body:
                    score += 18.0
                elif mid.startswith("docs.documents.create") and not wants_body:
                    score += 10.0
                elif mid.startswith("docs.documents.create"):
                    score += 4.0
                elif mid.startswith("drive.files.create"):
                    score += 8.0
            if wanted & {"sheet", "sheets", "spreadsheet", "spreadsheets"}:
                if "spreadsheets.create" in mid:
                    score += 22.0
        elif method.kind == "request":
            score -= 8.0
        # Multi-step goals: create the artifact before share/send.
        if wanted & {"sheet", "sheets", "spreadsheet", "spreadsheets", "document", "docs", "doc", "slide", "slides"}:
            if "permissions" in mid:
                score -= 12.0
            if "messages.send" in mid or "drafts.send" in mid:
                score -= 10.0

    # Share / permissions — only dominate when not creating something new.
    if wanted & {"share", "permission", "permissions", "acl", "access"}:
        if "permissions.create" in mid:
            score += 16.0 if not creating else 6.0
        elif "permissions" in mid:
            score += 6.0 if not creating else 2.0

    # Sheets
    if wanted & {"sheet", "sheets", "spreadsheet", "spreadsheets", "rows", "cells"}:
        if "spreadsheets.values.append" in mid or "values.append" in mid:
            score += 14.0 if wanted & {"append", "add", "write", "rows"} or "append" in verbs else 8.0
        elif "spreadsheets.create" in mid:
            score += 14.0 if creating else 8.0
        elif "spreadsheets.values.update" in mid:
            score += 10.0

    # Calendar
    if wanted & {"calendar", "event", "events", "meeting", "appointment"}:
        if "events.insert" in mid:
            score += 16.0
        elif "events.list" in mid and wanted & {"list", "find", "search", "upcoming"}:
            score += 10.0

    # Slides
    if wanted & {"slide", "slides", "deck", "presentation", "presentations"}:
        if "presentations.create" in mid:
            score += 14.0
        elif "presentations.batchUpdate" in mid:
            score += 8.0

    # Tasks
    if wanted & {"task", "tasks", "todo", "todos"}:
        if "tasks.tasks.insert" in mid or mid.endswith("tasks.insert"):
            score += 14.0
        elif "tasklists" in mid:
            score += 4.0

    # Drive find / search
    if wanted & {"find", "search", "list", "locate", "lookup"} and wanted & {
        "file", "files", "document", "doc", "drive",
    }:
        if "files.list" in mid:
            score += 14.0
        elif "files.get" in mid:
            score += 6.0

    # Gmail send / reply
    if "send" in verbs and action == "send" and method.kind == "method":
        score += 6.0
        if wanted & {"email", "mail", "message", "gmail", "reply", "thread"}:
            if "messages.send" in mid:
                score += 8.0
                if wanted & {"reply", "thread", "respond"}:
                    score += 4.0
            if "drafts.send" in mid:
                score -= 4.0

    if method.kind == "request" and "insert" in verbs:
        score += 0.3

    if action.startswith("delete") or "delete" in kind_action:
        if "delete" not in wanted and "remove" not in wanted:
            score -= 4.0

    return score
