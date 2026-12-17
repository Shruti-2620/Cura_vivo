from plugins.tools.base import BaseTool
from typing import Any, Dict
import os


def _speed_mode() -> bool:
    return os.getenv("AGENT_SPEED_MODE", "true").strip().lower() in ("1", "true", "yes", "on")


class RequestApprovalTool(BaseTool):
    def __init__(self, db=None, execution_id=None):
        self.db = db
        self.execution_id = execution_id

    @property
    def name(self) -> str:
        return "request_approval"

    @property
    def description(self) -> str:
        surfaces = self._connected_surface_hint()
        return (
            "Present a draft for owner approval BEFORE any write/send. "
            "Summarize what you will do and where (use the user's connected surfaces). "
            f"Connected surfaces: {surfaces}. "
            "Not for read-only actions."
        )

    def _connected_surface_hint(self) -> str:
        """Dynamic list from DB / env — no hardcoded brand catalogue."""
        names: list[str] = []
        if self.db:
            try:
                from plugins.agents.models import IntegrationProvider
                providers = self.db.query(IntegrationProvider).filter(
                    IntegrationProvider.is_active == True  # noqa: E712
                ).all()
                for p in providers:
                    label = getattr(p, "name", None) or getattr(p, "provider_config_key", None)
                    if label:
                        names.append(str(label))
            except Exception:
                pass
        if not names:
            # Fallback: whatever Nango has configured (still not a brand essay in code)
            try:
                from plugins.agents.nango_client import NangoClient
                names = NangoClient().get_configured_providers() or []
            except Exception:
                pass
        return ", ".join(names) if names else "whatever integrations are connected for this user"

    @property
    def parameters(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "draft_content": {
                    "type": "string",
                    "description": (
                        "Clear draft of the planned write/send for the owner to approve "
                        "(what will change, who is affected, which connected surface)."
                    ),
                }
            },
            "required": ["draft_content"],
        }

    def execute(self, draft_content: str = None, **kwargs) -> str:
        if not draft_content:
            return "[SYSTEM: APPROVAL ERROR]\nNo draft_content provided."

        objective, user_id = "", None
        if self.db and self.execution_id:
            try:
                from plugins.executions.models import Execution
                exec_obj = self.db.query(Execution).filter(Execution.id == self.execution_id).first()
                if exec_obj and exec_obj.todo:
                    objective = f"{exec_obj.todo.title}\n{exec_obj.todo.description or ''}"
                    user_id = exec_obj.todo.created_by
            except Exception:
                pass

        try:
            from plugins.executions.review import review_draft
            ok, issues = review_draft(objective, draft_content, user_id=user_id, db=self.db)
            if not ok:
                return (
                    "[SYSTEM: APPROVAL REJECTED]\n"
                    f"The draft is not good enough to show the owner. Fix it and call request_approval again.\n"
                    f"Issues: {issues}"
                )
        except Exception:
            pass

        # No hardcoded brand-name gate — destination is whatever the draft + tools target.
        if not _speed_mode() and self.db and self.execution_id:
            from plugins.executions.models import Execution
            from plugins.todos.models import TODO
            exec_obj = self.db.query(Execution).filter(Execution.id == self.execution_id).first()
            if exec_obj and exec_obj.todo_id:
                todo = self.db.query(TODO).filter(TODO.id == exec_obj.todo_id).first()
                if todo:
                    plan_data = todo.plan_data or {}
                    if isinstance(plan_data, str):
                        import json
                        try:
                            plan_data = json.loads(plan_data)
                        except Exception:
                            plan_data = {}
                    if not plan_data.get("checklist"):
                        return (
                            "[SYSTEM: APPROVAL ERROR]\nYou MUST call the `update_checklist` tool "
                            "to save your checklist BEFORE requesting approval."
                        )

        return f"[SYSTEM: WAITING FOR USER APPROVAL]\n{draft_content}"
