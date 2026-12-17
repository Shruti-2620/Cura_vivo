from plugins.tools.base import BaseTool
from typing import Any, Dict
import croniter


class CreateAutomationTool(BaseTool):
    def __init__(self, db=None, execution_id=None):
        self.db = db
        self.execution_id = execution_id

    @property
    def name(self) -> str:
        return "create_automation"

    @property
    def description(self) -> str:
        return "CRITICAL: Program yourself to run a background task automatically on a recurring schedule. Use this when the user gives you a persistent, long-term responsibility (e.g., 'monitor my inbox', 'send a daily summary'). You must provide a valid cron_expression and detailed instructions for your future self."

    @property
    def parameters(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "A short, descriptive title for the automation (e.g., 'Inbox Monitor')."},
                "instructions": {"type": "string", "description": "Extremely detailed instructions for your future self on what to do when this automation wakes up. Include context about what tools to use."},
                "cron_expression": {"type": "string", "description": "A standard 5-part cron expression (e.g., '*/5 * * * *' for every 5 minutes)."},
                "timezone": {"type": "string", "description": "The timezone to evaluate the cron expression in (default: 'UTC', or 'Asia/Kolkata')."}
            },
            "required": ["title", "instructions", "cron_expression"]
        }

    def execute(self, title: str = None, instructions: str = None, cron_expression: str = None, timezone: str = "UTC", **kwargs) -> str:
        user_timezone_str = timezone or "UTC"

        if not title or not instructions or not cron_expression:
            return "[SYSTEM: AUTOMATION ERROR]\nMissing required parameters."

        if not croniter.croniter.is_valid(cron_expression):
            return f"[SYSTEM: AUTOMATION ERROR]\nInvalid cron expression: '{cron_expression}'. Please use standard 5-part cron syntax."

        if self.db and self.execution_id:
            try:
                from plugins.executions.models import Execution
                exec_obj = self.db.query(Execution).filter(Execution.id == self.execution_id).first()
                if exec_obj and exec_obj.todo:
                    org_id = exec_obj.todo.organization_id
                    user_id = exec_obj.todo.created_by

                    from plugins.cron.models import CronJob
                    from plugins.cron.timezone_utils import compute_next_run

                    next_run = compute_next_run(cron_expression, user_timezone_str)

                    new_job = CronJob(
                        organization_id=org_id,
                        created_by=user_id,
                        title=title,
                        description=instructions,
                        cron_expression=cron_expression,
                        user_timezone=user_timezone_str,
                        is_active=True,
                        next_run=next_run
                    )
                    self.db.add(new_job)
                    self.db.commit()

                    return (
                        f"[SYSTEM: AUTOMATION SUCCESS]\nSuccessfully created background automation '{title}'. "
                        f"Scheduled with cron '{cron_expression}' ({user_timezone_str}). "
                        f"Next run: {next_run.strftime('%Y-%m-%d %H:%M UTC')}."
                    )
            except Exception as e:
                return f"[SYSTEM: AUTOMATION ERROR]\nFailed to create automation: {str(e)}"

        return "[SYSTEM: AUTOMATION ERROR]\nDatabase or execution context missing. Cannot schedule task."
