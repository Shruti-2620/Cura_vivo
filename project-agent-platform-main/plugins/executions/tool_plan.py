"""Order and overlap tool calls from each tool's effect flag, not a name list."""
from __future__ import annotations


def effect_of(tool, data: dict | None = None) -> str:
    """Prefer a per-call effect when the tool can derive one from its arguments."""
    if data is not None and hasattr(tool, "effect_for"):
        try:
            return tool.effect_for(data) or "write"
        except Exception:
            pass
    return getattr(tool, "effect", "write") or "write"


def needs_approval_of(tool, data: dict | None = None) -> bool:
    if hasattr(tool, "needs_approval_for"):
        try:
            return bool(tool.needs_approval_for(data))
        except Exception:
            pass
    return bool(getattr(tool, "needs_approval", False))


def can_start_early(effect: str) -> bool:
    return effect == "read"


def order_calls(calls: list, effect_for) -> list:
    """Reads first (they may already be running), then writes, then finish.

    Within writes, create/find before append/share/send so parallel tool batches
    don't call values.append with a placeholder id before create returns.
    """
    reads, writes, finishes = [], [], []
    for call in calls:
        kind = effect_for(call)
        if kind == "read":
            reads.append(call)
        elif kind == "finish":
            finishes.append(call)
        else:
            writes.append(call)

    def _write_rank(call) -> int:
        blob = ""
        try:
            args = getattr(getattr(call, "function", None), "arguments", None) or ""
            blob = str(args).lower()
            name = str(getattr(getattr(call, "function", None), "name", "") or "").lower()
            blob = f"{name} {blob}"
        except Exception:
            pass
        # Lower runs earlier
        if "spreadsheets.create" in blob or "files.create" in blob or "documents.create" in blob:
            return 0
        if "files.list" in blob or "find_capability" in blob:
            return 1
        if "values.append" in blob or "values.update" in blob or "batchupdate" in blob:
            return 2
        if "permissions.create" in blob:
            return 3
        if "messages.send" in blob or ".send" in blob:
            return 4
        return 2

    writes.sort(key=_write_rank)
    return reads + writes + finishes


_WRITE_WORDS = ("send", "share", "reply", "update", "delete", "write", "create")


def refuse_delegate(delegations) -> str | None:
    """None means the parent may run these reads. Otherwise the error sentence."""
    if not delegations:
        return "Missing delegations array."
    if len(delegations) > 2:
        return "At most 2 independent reads. Do not delegate writes or sends."
    for item in delegations or []:
        blob = f"{item.get('instructions') or ''} {item.get('agent_name') or ''}".lower()
        if any(word in blob for word in _WRITE_WORDS):
            return (
                "Writes and sends stay on the parent. Delegate reads only. "
                "On THIS worker use call_capability for creates/shares/sends "
                "(e.g. calendar.events.insert with sendUpdates=all, then gmail.users.messages.send)."
            )
    return None


def visible_for_scopes(tools: list, labels: set[str] | None) -> list:
    """Drop tools that declare scopes the user does not have. Internal tools stay."""
    connected = {str(x).lower() for x in (labels or set())}
    kept = []
    for tool in tools:
        needed = {str(s).lower() for s in (getattr(tool, "required_scopes", None) or set())}
        if not needed or needed & connected:
            kept.append(tool)
    return kept
