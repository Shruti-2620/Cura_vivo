from plugins.tools.base import BaseTool
from plugins.tools.search import SearchWebTool
from plugins.tools.python import ExecutePythonTool
from plugins.tools.approval import RequestApprovalTool
from plugins.tools.orchestration import DelegateTool, CompleteTool
from plugins.tools.security import SaveCredentialTool
from plugins.tools.search_api import SearchApiDocsTool
from plugins.tools.integration import RequestIntegrationTool
from plugins.tools.todo import CreateTodoTool
from plugins.tools.memory import SaveMemoryTool
from plugins.tools.checklist import UpdateChecklistTool
from plugins.tools.automation import CreateAutomationTool
from plugins.intelligence.save_signal_tool import SaveSignalTool

from plugins.tools.knowledge import SearchKnowledgeTool
from plugins.tools.document import WriteDocumentTool
from plugins.tools.capability import CallCapabilityTool, FindCapabilityTool, specs_configured


# Context-scoped tool packs — fewer schemas = fewer prompt tokens every turn
TOOL_PACKS = {
    "core": [
        "find_capability",
        "call_capability",
        "request_approval",
        "complete",
        "save_memory",
        "search_knowledge",
        "execute_python",
    ],
    "fast": [
        "find_capability",
        "call_capability",
        "request_approval",
        "complete",
        "save_memory",
        "search_knowledge",
        "search_web",
        "search_api_docs",
        "create_todo",
        "request_integration",
        "write_document",
        "execute_python",
    ],
    "gmail": [
        "find_capability",
        "call_capability",
        "request_approval",
        "complete",
        "save_memory",
        "search_knowledge",
        # No create_todo — reminders/deadlines go to Google Tasks via call_capability.
        # create_todo spawns a second Task Board agent and doubles the work.
        "save_signal",
        "write_document",
        "search_api_docs",
        "execute_python",
    ],
    "chat": [
        "find_capability",
        "call_capability",
        "request_approval",
        "complete",
        "save_memory",
        "search_knowledge",
        "search_web",
        "search_api_docs",
        "create_todo",
        "create_automation",
        "request_integration",
        "save_credential",
        "write_document",
        "update_checklist",
        "delegate",
        "save_signal",
        "execute_python",
    ],
    "full": None,  # all tools
}


def _all_tool_instances(db=None, user_id=None, execution_id=None, state=None):
    tools = [
        SearchWebTool(),
        SearchApiDocsTool(),
        ExecutePythonTool(db=db, user_id=user_id, execution_id=execution_id, state=state),
        SaveCredentialTool(db=db, user_id=user_id),
        RequestApprovalTool(db=db, execution_id=execution_id),
        RequestIntegrationTool(),
        DelegateTool(db=db, state=state),
        CompleteTool(db=db, execution_id=execution_id),
        CreateTodoTool(db=db, user_id=user_id, execution_id=execution_id),
        SaveMemoryTool(db=db, user_id=user_id, execution_id=execution_id),
        UpdateChecklistTool(db=db, user_id=user_id, execution_id=execution_id),
        CreateAutomationTool(db=db, execution_id=execution_id),
        SaveSignalTool(db=db, execution_id=execution_id),
        WriteDocumentTool(db=db, execution_id=execution_id),
    ]
    if db and user_id:
        tools.append(SearchKnowledgeTool(db=db, user_id=user_id, execution_id=execution_id))
        # Only offered when some provider row points at a spec; otherwise raw scripting stands.
        if specs_configured(db):
            tools.append(
                FindCapabilityTool(db=db, user_id=user_id, execution_id=execution_id, state=state)
            )
            tools.append(
                CallCapabilityTool(db=db, user_id=user_id, execution_id=execution_id, state=state)
            )
    return [t for t in tools if t is not None]


def resolve_tool_pack(trigger: str | None = None, has_subagents: bool = False) -> str:
    import os
    forced = os.getenv("AGENT_TOOL_PACK")
    if forced:
        return forced.strip().lower()
    if trigger == "gmail_push_notification":
        return "fast"
    speed = os.getenv("AGENT_SPEED_MODE", "true").strip().lower() in ("1", "true", "yes", "on")
    # Interactive twin work stays on the lean pack even when subagents exist —
    # delegate is for parallel reads, not for creates/sends (and models over-use it).
    if has_subagents and not speed:
        return "chat"
    if speed:
        return "fast"
    return "chat"


def get_all_tools(db=None, user_id=None, execution_id=None, state=None, trigger: str | None = None):
    """Factory: load only the tool pack needed for this run."""
    has_subagents = bool(
        state
        and getattr(state, "context", None)
        and (state.context.execution_context or {}).get("subagents")
    )
    pack_name = resolve_tool_pack(trigger, has_subagents=has_subagents)
    all_tools = _all_tool_instances(db=db, user_id=user_id, execution_id=execution_id, state=state)

    allowed = TOOL_PACKS.get(pack_name)
    if allowed is None:  # full
        return filter_for_user(all_tools, user_id=user_id, db=db)

    allowed_set = set(allowed)
    # Parallel reads only when the chat/full pack is active — do not hand
    # interactive speed runs a write-tempting delegate tool.
    if has_subagents and pack_name in ("chat", "full"):
        allowed_set.add("delegate")

    packed = [t for t in all_tools if t.name in allowed_set]
    return filter_for_user(packed, user_id=user_id, db=db)


def filter_for_user(tools, user_id=None, db=None):
    """Keep internal tools. Drop a tool only when it declares scopes this user lacks."""
    if not user_id:
        return tools
    try:
        from plugins.executions.workspace_scope import load_capabilities
        from plugins.executions.tool_plan import visible_for_scopes
        labels = load_capabilities(user_id, db).labels
    except Exception:
        return tools
    return visible_for_scopes(tools, labels)


def init_plugin(app):
    pass
