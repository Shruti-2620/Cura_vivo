from sqlalchemy.orm import Session
from plugins.executions.models import Execution
from plugins.todos.models import TODO
from plugins.agents.models import AgentDefinition, AgentToolPermission
from plugins.agents.tool_models import ToolRegistry
from plugins.agents.composio import ComposioClient

class AgentRuntime:
    def __init__(self, db: Session, execution: Execution):
        self.db = db
        self.execution = execution
        
    def _resolve_context(self):
        todo = self.db.query(TODO).filter(TODO.id == self.execution.todo_id).first()
        agent = self.db.query(AgentDefinition).filter(AgentDefinition.id == self.execution.agent_id).first()
        
        tool_perms = self.db.query(AgentToolPermission).filter(AgentToolPermission.agent_id == agent.id).all()
        allowed_tools = [p.tool_id for p in tool_perms]
        
        current_state = self.execution.agent_state
        
        return {
            "organization_id": self.execution.organization_id,
            "todo": todo.description,
            "system_prompt": agent.system_prompt,
            "model_config": agent.model_config,
            "allowed_tools": allowed_tools,
            "state": current_state
        }
        
    def invoke_hermes(self):
        context = self._resolve_context()
        print(f"[AgentRuntime] Starting Hermes for Execution {self.execution.id}...")
        
        if "github_create_issue" in context["allowed_tools"]:
            tool_call = {
                "type": "tool_call",
                "tool": "github_create_issue",
                "params": {"repo": "test", "title": "Fix bug"}
            }
            return tool_call
            
        return {
            "type": "completion",
            "result": "Finished working on TODO without tools"
        }
        
    def process_tool_result(self, tool_name: str, result: dict):
        state = self.execution.agent_state or {}
        if "tool_results" not in state:
            state["tool_results"] = []
            
        state["tool_results"].append({
            "tool": tool_name,
            "result": result
        })
        self.execution.agent_state = state
        self.db.commit()
