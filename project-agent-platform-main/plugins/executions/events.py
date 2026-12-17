import json
from datetime import datetime
from sqlalchemy.orm import Session
from plugins.executions.models import Execution, ExecutionStep

class EventSystem:
    @staticmethod
    def emit(event_type: str, data: dict):
        event = {
            "type": event_type,
            "timestamp": datetime.utcnow().isoformat(),
            "data": data
        }
        print(f"[EVENT] {json.dumps(event)}")
        return event

    @staticmethod
    def execution_created(execution: Execution):
        EventSystem.emit("EXECUTION_CREATED", {
            "execution_id": execution.id,
            "organization_id": execution.organization_id,
            "todo_id": execution.todo_id,
            "agent_id": execution.agent_id
        })

    @staticmethod
    def execution_started(execution: Execution):
        EventSystem.emit("EXECUTION_STARTED", {"execution_id": execution.id})

    @staticmethod
    def step_started(step: ExecutionStep):
        EventSystem.emit("STEP_STARTED", {
            "execution_id": step.execution_id,
            "step_id": step.id,
            "step_type": step.step_type,
            "name": step.name
        })

    @staticmethod
    def tool_invoked(step: ExecutionStep, tool_name: str):
        EventSystem.emit("TOOL_INVOKED", {
            "execution_id": step.execution_id,
            "step_id": step.id,
            "tool_name": tool_name
        })
        
    @staticmethod
    def execution_completed(execution: Execution):
        EventSystem.emit("EXECUTION_COMPLETED", {"execution_id": execution.id})

    @staticmethod
    def execution_failed(execution: Execution, reason: str):
        EventSystem.emit("EXECUTION_FAILED", {
            "execution_id": execution.id,
            "reason": reason
        })
