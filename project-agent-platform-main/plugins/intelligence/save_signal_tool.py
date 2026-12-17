from plugins.tools.base import BaseTool
from typing import Any, Dict
import json

class SaveSignalTool(BaseTool):
    def __init__(self, db=None, execution_id=None):
        self.db = db
        self.execution_id = execution_id

    @property
    def name(self) -> str:
        return "save_signal"
        
    @property
    def description(self) -> str:
        return "Save a discovery or alert to the user's live Home Dashboard. Use this when monitoring in the background to surface important info without creating a chat message."
        
    @property
    def parameters(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "source": {"type": "string", "description": "e.g., 'gmail', 'calendar', 'slack'"},
                "signal_type": {"type": "string", "description": "e.g., 'ALERT', 'MEETING', 'ASSIGNMENT', 'APPROVAL_REQUIRED'"},
                "title": {"type": "string", "description": "Short title for the dashboard card"},
                "body": {"type": "string", "description": "Summary text to display"},
                "requires_approval": {"type": "boolean", "description": "Set to True if the user needs to click 'Approve' to execute an action"},
                "approval_payload": {"type": "string", "description": "If requires_approval is True, specify the exact action payload (e.g. JSON describing the email to send)"}
            },
            "required": ["source", "signal_type", "title", "body"]
        }
        
    def execute(self, source: str = None, signal_type: str = None, title: str = None, body: str = None, requires_approval: bool = False, approval_payload: str = None, **kwargs) -> str:
        if not self.db or not self.execution_id:
            return "[SYSTEM: ERROR]\nDatabase or execution context missing."
            
        try:
            from plugins.executions.models import Execution
            from plugins.intelligence.models import Signal
            
            exec_obj = self.db.query(Execution).filter(Execution.id == self.execution_id).first()
            if not exec_obj or not exec_obj.todo:
                return "[SYSTEM: ERROR]\nCannot find parent TODO."
                
            org_id = exec_obj.todo.organization_id
            user_id = exec_obj.todo.created_by
            
            payload_json = None
            if requires_approval and approval_payload:
                try:
                    payload_json = json.loads(approval_payload)
                except:
                    payload_json = {"action": approval_payload}
            
            new_signal = Signal(
                organization_id=org_id,
                user_id=user_id,
                source=source,
                signal_type=signal_type,
                title=title,
                body=body,
                requires_approval=requires_approval,
                approval_payload=payload_json
            )
            self.db.add(new_signal)
            self.db.commit()
            
            return f"[SYSTEM: SUCCESS]\nSaved signal '{title}' to the Dashboard."
        except Exception as e:
            return f"[SYSTEM: ERROR]\nFailed to save signal: {e}"
