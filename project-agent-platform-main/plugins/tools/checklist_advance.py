"""Advance the live checklist when a capability call actually succeeds."""
from __future__ import annotations

import json
from typing import Any


def _parse_plan(raw) -> dict:
    if isinstance(raw, dict):
        return dict(raw)
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {}
        except Exception:
            return {}
    return {}


def _keywords_for_method(method_id: str) -> tuple[str, ...]:
    mid = (method_id or "").lower()
    if "permissions.create" in mid or "permissions.update" in mid:
        return ("share", "permission", "access", "reader", "writer", "shared", "update")
    if "permissions.list" in mid or "permissions.get" in mid:
        return ("check", "already", "shared", "permission", "access")
    if "messages.send" in mid or mid.endswith(".send"):
        return ("email", "mail", "send", "notify", "notification", "message")
    if "spreadsheets.create" in mid or "values.append" in mid:
        return ("sheet", "spreadsheet", "create", "tracker")
    if "presentations.create" in mid:
        return ("slide", "deck", "presentation", "create")
    if "events.insert" in mid:
        return ("calendar", "event", "meeting", "invite")
    if "tasks" in mid and "insert" in mid:
        return ("task", "todo", "follow")
    if "files.create" in mid or "files.copy" in mid:
        return ("create", "doc", "document", "drive", "file", "brief", "write")
    if "files.list" in mid or "files.get" in mid:
        return ("find", "search", "list", "locate", "retrieve", "shareable", "link", "drive")
    return ()


def pick_checklist_index(items: list, method_id: str) -> int | None:
    """Best pending checklist row for this capability method, or None."""
    keys = _keywords_for_method(method_id)
    if not keys or not isinstance(items, list):
        return None
    pending = [
        (i, item)
        for i, item in enumerate(items)
        if isinstance(item, dict) and str(item.get("status") or "pending") == "pending"
    ]
    if not pending:
        return None

    def score(item: dict) -> int:
        task = str(item.get("task") or "").lower()
        return sum(1 for k in keys if k in task)

    ranked = sorted(pending, key=lambda pair: score(pair[1]), reverse=True)
    best_i, best_item = ranked[0]
    if score(best_item) <= 0:
        return None
    return best_i


def advance_checklist_for_capability(
    db,
    execution_id: str | None,
    method_id: str,
) -> bool:
    """Mark one matching pending checklist item completed. Returns True if updated."""
    if not db or not execution_id or not method_id:
        return False
    try:
        from plugins.executions.models import Execution
        from plugins.todos.models import TODO
        from sqlalchemy.orm.attributes import flag_modified

        exec_obj = db.query(Execution).filter(Execution.id == execution_id).first()
        if not exec_obj or not exec_obj.todo_id:
            return False
        todo = db.query(TODO).filter(TODO.id == exec_obj.todo_id).first()
        if not todo:
            return False

        plan = _parse_plan(todo.plan_data)
        items = plan.get("checklist")
        if not isinstance(items, list) or not items:
            return False

        idx = pick_checklist_index(items, method_id)
        if idx is None:
            return False

        new_items: list[Any] = []
        for i, item in enumerate(items):
            if not isinstance(item, dict):
                new_items.append(item)
                continue
            row = dict(item)
            if i == idx:
                row["status"] = "completed"
            new_items.append(row)

        new_plan = dict(plan)
        new_plan["checklist"] = new_items
        todo.plan_data = new_plan
        flag_modified(todo, "plan_data")
        db.commit()
        return True
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        return False
