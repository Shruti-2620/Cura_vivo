from plugins.tools.base import BaseTool
from typing import Any, Dict
import json
import traceback

class UpdateChecklistTool(BaseTool):
    def __init__(self, db=None, user_id=None, execution_id=None):
        self.db = db
        self.user_id = user_id
        self.execution_id = execution_id
        
    @property
    def name(self) -> str:
        return "update_checklist"
        
    @property
    def description(self) -> str:
        return "Save or update a task checklist. Use this to permanently store your planned tasks in a sticky note so the user can easily see your live progress."
        
    @property
    def parameters(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "items": {
                    "type": "array",
                    "description": "List of checklist items.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "task": {"type": "string", "description": "A short, readable description of the task."},
                            "status": {"type": "string", "enum": ["pending", "completed", "failed"], "description": "The status of this specific task."},
                            "reason": {"type": "string", "description": "If failed, state the reason here."}
                        },
                        "required": ["task", "status"]
                    }
                }
            },
            "required": ["items"]
        }
        
    def execute(self, items: list = None, **kwargs) -> str:
        if not items:
            return "[SYSTEM: CHECKLIST ERROR]\nMissing items."
            
        if not self.db or not self.execution_id:
            return "[SYSTEM: CHECKLIST ERROR]\nDatabase or Execution context missing."
            
        try:
            from plugins.executions.models import Execution
            from plugins.todos.models import TODO
            
            exec_obj = self.db.query(Execution).filter(Execution.id == self.execution_id).first()
            if not exec_obj or not exec_obj.todo_id:
                return "[SYSTEM: CHECKLIST ERROR]\nCould not resolve TODO context."
                
            todo = self.db.query(TODO).filter(TODO.id == exec_obj.todo_id).first()
            if not todo:
                return "[SYSTEM: CHECKLIST ERROR]\nTODO not found."
                
            # Update the plan_data
            plan_data = todo.plan_data or {}
            # If it's a string, convert to dict
            if isinstance(plan_data, str):
                try:
                    plan_data = json.loads(plan_data)
                except:
                    plan_data = {}
                    
            # Important: to trigger SQLAlchemy mutation tracking on JSON, we assign a new dict
            new_plan_data = dict(plan_data)
            new_plan_data["checklist"] = items
            todo.plan_data = new_plan_data
            
            # Use flag_modified if necessary, but assigning a new dict usually works
            from sqlalchemy.orm.attributes import flag_modified
            flag_modified(todo, "plan_data")
            
            self.db.commit()
            
            return "[SYSTEM: CHECKLIST SAVED]\nThe checklist has been successfully pinned to the user's screen."
        except Exception as e:
            return f"[SYSTEM: CHECKLIST ERROR]\n{traceback.format_exc()}"
