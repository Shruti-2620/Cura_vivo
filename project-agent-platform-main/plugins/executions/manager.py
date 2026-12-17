from sqlalchemy.orm import Session
from plugins.executions.models import Execution, ExecutionStep, ExecutionCheckpoint
from plugins.executions.events import EventSystem
from plugins.executions.state import AgentState, AgentIdentity, AgentContext, ExecutionInfo
from plugins.executions.runtime import AgentRuntime
import json


class ExecutionManager:
    """
    H-032 Execution Manager: Manages execution lifecycle, allocation, monitoring, and control.
    """
    def __init__(self, db: Session):
        self.db = db

    def _create_initial_state(self, execution: Execution) -> AgentState:
        todo = execution.todo
        agent_def = execution.agent

        # Subagent discovery for context
        subagents_context = []
        if execution.sub_executions:
            for sub in execution.sub_executions:
                subagents_context.append({
                    "name": sub.agent.name,
                    "description": sub.agent.description
                })
                # Nested children under a lead orchestrator
                for nested in (sub.sub_executions or []):
                    subagents_context.append({
                        "name": nested.agent.name,
                        "description": nested.agent.description
                    })

        identity = AgentIdentity(
            agent_id=str(agent_def.id),
            execution_id=str(execution.id)
        )

        system_instructions = agent_def.system_instructions or "You are a helpful assistant."

        universal_rule = (
            "\n\nYou are the user's DIGITAL TWIN. Prefer action over questions; "
            "use only Connected providers; if you do not know the API, search, then execute_python. "
            "get_secret(provider) is that provider's token. "
            "A reply stays on the existing thread. Print the id the API returns. "
            "request_approval before writes/sends unless the user already said proceed."
        )

        if universal_rule not in system_instructions:
            system_instructions += universal_rule

        user_id = todo.created_by if todo else None
        context_dict = {
            "organization_context": {
                "organization_id": execution.organization_id,
                "user_id": user_id
            },
            "workflow_context": {
                "objective": f"{todo.title}\n{todo.description or ''}" if todo else "Continue the task."
            },
            "execution_context": {
                "system_instructions": system_instructions,
                "subagents": subagents_context
            }
        }

        metadata_dict = {}

        # Merge pre-existing state if injected by orchestrator/routes
        if execution.agent_state and isinstance(execution.agent_state, dict):
            if "context" in execution.agent_state:
                injected_ctx = execution.agent_state["context"] or {}
                if "workflow_context" in injected_ctx:
                    context_dict["workflow_context"].update(injected_ctx["workflow_context"])
                if "organization_context" in injected_ctx:
                    context_dict["organization_context"].update(injected_ctx["organization_context"])
                if "execution_context" in injected_ctx:
                    context_dict["execution_context"].update(injected_ctx["execution_context"])
            if "messages" in execution.agent_state:
                metadata_dict["messages"] = execution.agent_state["messages"]
            # Mid-run / chat queued replies live under agent_state.metadata
            if "metadata" in execution.agent_state and isinstance(execution.agent_state["metadata"], dict):
                metadata_dict.update(execution.agent_state["metadata"])

        context = AgentContext(**context_dict)

        state = AgentState(
            identity=identity,
            context=context,
            execution=ExecutionInfo(status="RUNNING")
        )
        state.metadata = metadata_dict
        return state

    def _merge_execution_output(self, execution: Execution, final_state) -> dict:
        """Merge final runtime output with mid-run saves so documents/messages aren't lost."""
        prev = execution.output if isinstance(execution.output, dict) else {}
        new = final_state.io.final_output if isinstance(final_state.io.final_output, dict) else {}
        meta_docs = []
        if isinstance(getattr(final_state, "metadata", None), dict):
            meta_docs = final_state.metadata.get("documents") or []

        merged = {**prev, **new}
        # Prefer the richest document list (most content bytes), not merely the first non-empty
        def _doc_score(docs):
            if not isinstance(docs, list) or not docs:
                return -1
            return sum(len((d or {}).get("content") or "") if isinstance(d, dict) else 0 for d in docs)

        candidates = [
            new.get("documents") if isinstance(new.get("documents"), list) else [],
            meta_docs if isinstance(meta_docs, list) else [],
            prev.get("documents") if isinstance(prev.get("documents"), list) else [],
        ]
        merged["documents"] = max(candidates, key=_doc_score)

        if not merged.get("messages") and prev.get("messages"):
            merged["messages"] = prev["messages"]
        if new.get("messages"):
            merged["messages"] = new["messages"]

        # Clear ephemeral live markers from completed runs
        merged.pop("live_status", None)
        return merged

    def _finalize_execution(self, execution: Execution, final_state=None, error: str | None = None):
        if final_state is not None:
            status = final_state.execution.status or "COMPLETED"
            if status == "RUNNING":
                status = "COMPLETED"
            execution.status = status
            execution.output = self._merge_execution_output(execution, final_state)
            if status == "FAILED":
                execution.error_message = (
                    getattr(final_state.errors, "error_message", None) or error or "Execution failed"
                )
                EventSystem.execution_failed(execution, reason=execution.error_message)
            else:
                EventSystem.execution_completed(execution)
        else:
            execution.status = "FAILED"
            execution.error_message = error or "Execution aborted"
            EventSystem.execution_failed(execution, reason=execution.error_message)

        if not execution.parent_execution_id and execution.todo:
            if execution.status in (
                "COMPLETED",
                "WAITING_FOR_REPLY",
                "WAITING_FOR_INTEGRATION",
                "WAITING_FOR_APPROVAL",
                "FAILED",
            ):
                execution.todo.status = execution.status
            elif execution.status == "RUNNING":
                execution.status = "FAILED"
                execution.todo.status = "FAILED"
        try:
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

        # Drop Docker sandboxes when the run is done (not while waiting — rare mid-task
        # Python session state is disposable; credentials/docs live in the DB).
        if execution.status in (
            "COMPLETED",
            "FAILED",
            "WAITING_FOR_REPLY",
            "WAITING_FOR_INTEGRATION",
            "WAITING_FOR_APPROVAL",
        ):
            try:
                from plugins.tools.python import cleanup_sandbox_for_execution
                cleanup_sandbox_for_execution(execution.id)
            except Exception:
                pass

    async def execute(self, execution_id: int):
        execution = self.db.query(Execution).filter(Execution.id == execution_id).first()

        if not execution:
            raise ValueError("Execution not found")

        if execution.status == "RUNNING":
            # Duplicate Redis delivery / race: another worker already claimed this run.
            # Do not fail the todo — the live worker owns it.
            import logging
            logging.getLogger("app.executions.manager").info(
                "Execution %s already RUNNING — skipping duplicate start",
                execution_id,
            )
            return

        if execution.status not in ["PENDING", "RETRYING", "PAUSED"]:
            raise ValueError(f"Execution in invalid state: {execution.status}")

        execution.status = "RUNNING"
        if not execution.parent_execution_id and execution.todo:
            execution.todo.status = "EXECUTING"
        self.db.commit()
        EventSystem.execution_started(execution)

        final_state = None
        err = None
        try:
            state = self._create_initial_state(execution)

            if execution.output and isinstance(execution.output, dict):
                if "messages" in execution.output:
                    state.metadata["messages"] = execution.output["messages"]
                if execution.output.get("documents"):
                    state.metadata["documents"] = list(execution.output["documents"])

            runtime = AgentRuntime()
            final_state = await runtime.execute(state, db=self.db)
        except Exception as e:
            import traceback
            traceback.print_exc()
            err = str(e)
        finally:
            # Never leave todo stuck on EXECUTING / execution on RUNNING
            if final_state is None and execution.status == "RUNNING":
                self._finalize_execution(execution, error=err or "Runtime crashed")
            elif final_state is not None:
                self._finalize_execution(execution, final_state=final_state, error=err)
            elif execution.status == "RUNNING":
                self._finalize_execution(execution, error=err or "Unknown abort")

    async def continue_execution(self, execution_id: int, user_message: str):
        from sqlalchemy.exc import OperationalError

        execution = self.db.query(Execution).filter(Execution.id == execution_id).first()

        if not execution:
            raise ValueError("Execution not found")

        if execution.status not in [
            "WAITING_FOR_REPLY",
            "WAITING_FOR_INTEGRATION",
            "WAITING_FOR_APPROVAL",
            "FAILED",
            "COMPLETED",
        ]:
            raise ValueError(f"Execution not waiting for reply or integration, current status: {execution.status}")

        execution.status = "RUNNING"
        if not execution.parent_execution_id and execution.todo:
            execution.todo.status = "EXECUTING"
        try:
            self.db.commit()
        except OperationalError:
            # Stale pooled connection — reopen and re-apply status before continuing.
            self.db.rollback()
            self.db.close()
            from app.database.database import SessionLocal
            self.db = SessionLocal()
            execution = self.db.query(Execution).filter(Execution.id == execution_id).first()
            if not execution:
                raise ValueError("Execution not found after DB reconnect")
            execution.status = "RUNNING"
            if not execution.parent_execution_id and execution.todo:
                execution.todo.status = "EXECUTING"
            self.db.commit()

        final_state = None
        err = None
        try:
            state = self._create_initial_state(execution)

            if execution.output and isinstance(execution.output, dict) and "messages" in execution.output:
                state.metadata["messages"] = execution.output["messages"]
            if execution.output and isinstance(execution.output, dict) and execution.output.get("documents"):
                state.metadata["documents"] = list(execution.output["documents"])

            state.metadata["user_reply"] = user_message

            if execution.agent_state and isinstance(execution.agent_state, dict):
                agent_state = dict(execution.agent_state)
                meta = dict(agent_state.get("metadata") or {})
                meta.pop("user_reply", None)
                agent_state["metadata"] = meta
                execution.agent_state = agent_state
                try:
                    self.db.commit()
                except OperationalError:
                    self.db.rollback()

            runtime = AgentRuntime()
            final_state = await runtime.execute(state, db=self.db)
        except Exception as e:
            import traceback
            traceback.print_exc()
            err = str(e)
        finally:
            if final_state is None and execution.status == "RUNNING":
                self._finalize_execution(execution, error=err or "Continue crashed")
            elif final_state is not None:
                self._finalize_execution(execution, final_state=final_state, error=err)
            elif execution.status == "RUNNING":
                self._finalize_execution(execution, error=err or "Unknown abort")


# Backward-compatible alias during migration
AgentManager = ExecutionManager
