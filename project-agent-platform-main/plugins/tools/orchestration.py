from plugins.tools.base import BaseTool
from typing import Any, Dict
import asyncio
import concurrent.futures


class DelegateTool(BaseTool):
    def __init__(self, db=None, state=None):
        self.db = db
        self.state = state

    @property
    def name(self) -> str:
        return "delegate"

    @property
    def description(self) -> str:
        return (
            "Delegate at most 2 independent read tasks. "
            "Do not delegate sends, shares, updates, or anything that writes."
        )

    @property
    def parameters(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "delegations": {
                    "type": "array",
                    "description": "List of subagents to delegate to in parallel.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "agent_name": {"type": "string", "description": "The exact name of the subagent"},
                            "instructions": {"type": "string", "description": "Detailed instructions for the subagent"}
                        },
                        "required": ["agent_name", "instructions"]
                    }
                }
            },
            "required": ["delegations"]
        }

    def execute(self, delegations: list = None, **kwargs) -> str:
        from plugins.executions.tool_plan import refuse_delegate
        refused = refuse_delegate(delegations)
        if refused:
            return f"[SYSTEM: DELEGATION ERROR]\n{refused}"

        parent_execution_id = None
        if self.state and self.state.identity.execution_id:
            parent_execution_id = int(self.state.identity.execution_id)

        org_context = {}
        if self.state and self.state.context:
            org_context = self.state.context.organization_context or {}

        def run_subagent(delegation):
            agent_name = delegation.get("agent_name")
            instructions = delegation.get("instructions")

            from app.database.database import SessionLocal
            from plugins.executions.models import Execution
            from plugins.executions.state import AgentState as SubAgentState, AgentIdentity, AgentContext, ExecutionInfo
            from plugins.executions.runtime import AgentRuntime

            thread_db = SessionLocal()
            try:
                sub_exec = None
                if parent_execution_id:
                    children = thread_db.query(Execution).filter(
                        Execution.parent_execution_id == parent_execution_id
                    ).all()
                    for se in children:
                        if se.agent and se.agent.name == agent_name:
                            sub_exec = se
                            break
                        # Also match nested children under a lead orchestrator
                        nested = thread_db.query(Execution).filter(
                            Execution.parent_execution_id == se.id
                        ).all()
                        for nested_se in nested:
                            if nested_se.agent and nested_se.agent.name == agent_name:
                                sub_exec = nested_se
                                break
                        if sub_exec:
                            break

                if not sub_exec:
                    return f"Subagent '{agent_name}' not found."

                sub_exec.status = "RUNNING"
                thread_db.commit()

                sub_state = SubAgentState(
                    identity=AgentIdentity(
                        agent_id=str(sub_exec.agent_id),
                        execution_id=str(sub_exec.id)
                    ),
                    context=AgentContext(
                        organization_context=org_context,
                        workflow_context={"objective": instructions},
                        execution_context={
                            "system_instructions": sub_exec.agent.system_instructions or ""
                        }
                    ),
                    execution=ExecutionInfo(status="RUNNING")
                )

                sub_runtime = AgentRuntime()
                # AgentRuntime.execute is async; tools run in a worker thread so asyncio.run is safe.
                sub_final_state = asyncio.run(sub_runtime.execute(sub_state, db=thread_db))

                sub_msg = "Subagent completed."
                if sub_final_state.io.final_output:
                    sub_msg = sub_final_state.io.final_output.get("response", {}).get(
                        "final_response",
                        str(sub_final_state.io.final_output)
                    )

                se = thread_db.query(Execution).filter(Execution.id == sub_exec.id).first()
                if se:
                    se.status = sub_final_state.execution.status
                    se.output = sub_final_state.io.final_output
                    thread_db.commit()

                return f"Agent {agent_name} returned:\n{sub_msg}"
            except Exception as e:
                return f"Agent {agent_name} generated an exception: {e}"
            finally:
                thread_db.close()

        results = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            future_to_agent = {executor.submit(run_subagent, d): d for d in delegations}
            for future in concurrent.futures.as_completed(future_to_agent):
                agent_name = future_to_agent[future].get("agent_name", "unknown")
                try:
                    results.append(future.result())
                except Exception as exc:
                    results.append(f"Agent {agent_name} generated an exception: {exc}")

        return "[SYSTEM: DELEGATION SUCCESS]\n" + "\n\n---\n\n".join(results)


class CompleteTool(BaseTool):
    def __init__(self, db=None, execution_id=None):
        self.db = db
        self.execution_id = execution_id

    @property
    def name(self) -> str:
        return "complete"

    @property
    def effect(self) -> str:
        return "finish"

    @property
    def description(self) -> str:
        import os
        speed = os.getenv("AGENT_SPEED_MODE", "true").strip().lower() in ("1", "true", "yes", "on")
        if speed:
            return "Call when the user-visible answer is ready. Prefer finishing over optional UI updates."
        return "Use this when the entire objective is fully complete. You MUST update_checklist before calling this to show the final statuses."

    @property
    def parameters(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "message": {"type": "string", "description": "A final summary of what you did"}
            },
            "required": ["message"]
        }

    def execute(self, message: str = None, **kwargs) -> str:
        if not message:
            return "[SYSTEM: COMPLETE ERROR]\nNo message provided."

        import os
        # Speed mode: don't burn an extra LLM turn on sticky-note checklist gates
        if os.getenv("AGENT_SPEED_MODE", "true").strip().lower() in ("1", "true", "yes", "on"):
            return "[SYSTEM: COMPLETION SUCCESS]"

        if self.db and self.execution_id:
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

                    checklist = plan_data.get("checklist", [])
                    if not checklist:
                        return "[SYSTEM: COMPLETE ERROR]\nYou MUST call the `update_checklist` tool one final time before completing to ensure the sticky note accurately reflects the final task statuses."

                    has_pending = any(item.get("status") == "pending" for item in checklist)
                    if has_pending:
                        return "[SYSTEM: COMPLETE ERROR]\nYou cannot complete the task while there are still 'pending' items in your checklist. You MUST call the `update_checklist` tool to mark the remaining items as either 'completed' or 'failed' (with a reason) so the user's UI is accurate."

        return "[SYSTEM: COMPLETION SUCCESS]"
