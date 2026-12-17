from plugins.tools.base import BaseTool
from typing import Any, Dict
import traceback


class CreateTodoTool(BaseTool):
    def __init__(self, db=None, user_id=None, execution_id=None):
        self.db = db
        self.user_id = user_id
        self.execution_id = execution_id

    @property
    def name(self) -> str:
        return "create_todo"

    @property
    def description(self) -> str:
        return (
            "Create a new multi-step objective on the user's Task Board (dashboard). "
            "Only when they explicitly want a separate board project. "
            "Never use for Gmail reminders, deadlines, or 'please note it' — "
            "those are Google Tasks via call_capability (tasks.tasks.insert)."
        )

    @property
    def parameters(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "The title of the task."},
                "description": {"type": "string", "description": "Detailed description or context for the task."}
            },
            "required": ["title"]
        }

    def execute(self, title: str = None, description: str = None, **kwargs) -> str:
        if not title:
            return "[SYSTEM: TODO ERROR]\nMissing title."

        if not self.db or not self.execution_id:
            return "[SYSTEM: TODO ERROR]\nDatabase or Execution context missing."

        try:
            from plugins.todos.models import TODO
            from plugins.executions.models import Execution
            from plugins.todos.service import start_plan_background

            exec_obj = self.db.query(Execution).filter(Execution.id == self.execution_id).first()
            if not exec_obj or not exec_obj.organization_id:
                return "[SYSTEM: TODO ERROR]\nCould not resolve organization context."

            # Gmail digital-twin runs must not spawn a second board agent for reminders.
            trigger = ""
            if isinstance(exec_obj.agent_state, dict):
                ctx = (exec_obj.agent_state.get("context") or {})
                if isinstance(ctx, dict):
                    wf = ctx.get("workflow_context") or {}
                    if isinstance(wf, dict):
                        trigger = str(wf.get("trigger") or "")
            if not trigger and exec_obj.todo and isinstance(exec_obj.todo.plan_data, dict):
                trigger = str(
                    (exec_obj.todo.plan_data.get("workflow") or {}).get("trigger")
                    or exec_obj.todo.plan_data.get("trigger")
                    or ""
                )
            if trigger == "gmail_push_notification" or (
                exec_obj.todo
                and str(exec_obj.todo.title or "").startswith("Incoming Gmail Event")
            ):
                return (
                    "[SYSTEM: TODO ERROR]\n"
                    "Do not create a Task Board todo from a Gmail event. "
                    "For deadlines/reminders/notes use call_capability "
                    "method=tasks.tasks.insert (Google Tasks), then reply in-thread. "
                    "Stay on this Incoming Gmail Event — do not spawn a second objective."
                )

            user_tz = "UTC"
            if exec_obj.todo and isinstance(exec_obj.todo.plan_data, dict):
                user_tz = exec_obj.todo.plan_data.get("user_timezone", "UTC")

            new_todo = TODO(
                organization_id=exec_obj.organization_id,
                created_by=self.user_id,
                title=title,
                description=description,
                status="PLANNING"
            )
            self.db.add(new_todo)
            self.db.commit()
            self.db.refresh(new_todo)

            start_plan_background(
                new_todo.id,
                exec_obj.organization_id,
                title,
                description or "",
                user_tz,
                self.user_id,
            )

            return (
                f"[SYSTEM: TODO CREATED]\nSuccessfully created task '{title}' with ID {new_todo.id}. "
                "Planning started; it will auto-execute if no clarifying questions are needed."
            )
        except Exception:
            return f"[SYSTEM: TODO ERROR]\n{traceback.format_exc()}"
