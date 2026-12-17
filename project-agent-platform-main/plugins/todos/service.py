"""Shared TODO planning + auto-execution used by HTTP routes and agent tools."""
import os
import re
import threading
import logging

from plugins.executions.workspace_scope import out_of_workspace_reason

logger = logging.getLogger("app.todos.service")


def _instant_plan(title: str, description: str, user_tz: str) -> dict:
    """Zero-LLM plan for clear single-agent objectives."""
    return {
        "intent_extracted": title,
        "memory_fact": None,
        "workflow_summary": "Direct Personal Assistant execution (fast path).",
        "agents": [],
        "required_inputs": [],
        "user_timezone": user_tz,
        "fast_path": True,
    }


def _needs_clarification(title: str, description: str) -> bool:
    text = f"{title}\n{description or ''}".lower()
    # Ambiguous destination without naming a connected surface
    vague_dest = bool(re.search(r"\b(send|post|share|message|upload)\b.+\b(to|on|via)\b", text))
    named = bool(re.search(
        r"\b(gmail|email|slack|notion|calendar|google|drive|docs|sheets|whatsapp|telegram)\b",
        text,
    ))
    return vague_dest and not named


def _can_fast_path(title: str, description: str) -> bool:
    """Skip orchestrator LLM when the ask is clear and single-step."""
    if os.getenv("TODO_FAST_PATH", "true").lower() not in ("1", "true", "yes"):
        return False
    if _needs_clarification(title, description):
        return False
    text = f"{title}\n{description or ''}".lower()
    # True multi-agent / orchestration cues — not ordinary "then send the link" sequencing.
    if re.search(r"\b(and also|after that|multi-agent|orchestrat|delegate to|sub-?agents?)\b", text):
        return False
    return True


_GOOGLE_TWIN_HINTS = (
    "gmail", "email", "mail", "calendar", "invite", "drive", "docs", "doc",
    "sheet", "spreadsheet", "slides", "task", "google",
)


def _collapse_agents_to_personal_assistant(agents_data: list) -> bool:
    """Calendar+mail(+Drive) shards are one Personal Assistant job, not Lead+subagents."""
    if not agents_data or len(agents_data) <= 1:
        return True
    for agent in agents_data:
        blob = f"{agent.get('name') or ''} {agent.get('description') or ''} {agent.get('system_prompt') or ''}".lower()
        if not any(h in blob for h in _GOOGLE_TWIN_HINTS):
            return False
    return True


def auto_execute_todo(
    todo_id: int,
    org_id: int,
    user_id: int,
    plan: dict,
    user_tz: str,
    db_session,
    objective_override: str | None = None,
):
    """Create Personal Assistant (+ optional subagents only when multi-agent) and launch."""
    from plugins.agents.manager import AgentManager
    from plugins.agents.models import AgentDefinition
    from plugins.executions.models import Execution
    from plugins.todos.models import TODO
    from plugins.executions.launcher import launch_execution

    manager = AgentManager(db_session)
    todo = db_session.query(TODO).filter(TODO.id == todo_id).first()
    if not todo:
        return None

    main_agent = db_session.query(AgentDefinition).filter(
        AgentDefinition.user_id == user_id,
        AgentDefinition.name == "Personal Assistant"
    ).first()

    if not main_agent:
        main_agent = manager.create_agent(
            organization_id=org_id,
            name="Personal Assistant",
            description="The user's primary AI proxy and orchestrator.",
            system_instructions="You are the user's persistent personal assistant.",
            model_config={"model": os.getenv("OPENAI_MODEL_NAME", "gpt-4o"), "temperature": 0.5}
        )
        main_agent.user_id = user_id
        db_session.commit()

    todo.agent_id = main_agent.id

    objective = objective_override or (
        f"{todo.title}\n{todo.description or ''}".strip() if todo.description else todo.title
    )
    steps = plan.get("steps") if isinstance(plan, dict) else None
    if steps:
        numbered = "\n".join(f"{i}. {step}" for i, step in enumerate(steps, 1))
        objective = (
            f"{objective}\n\nReviewed plan (follow this; do not invent extra work):\n{numbered}"
        )
    agent_state_dict = {
        "context": {
            "workflow_context": {
                "objective": objective,
                "user_timezone": user_tz,
            }
        }
    }

    if plan.get("memory_fact"):
        try:
            from plugins.memory.service import MemoryService
            mem_service = MemoryService(db_session)
            mem_service.save_memory(
                organization_id=org_id, user_id=user_id,
                content=plan["memory_fact"], category="preference"
            )
        except Exception as e:
            logger.warning("Auto memory save failed: %s", e)

    main_execution = Execution(
        organization_id=org_id, todo_id=todo.id,
        agent_id=main_agent.id, status="PENDING",
        parent_execution_id=None, agent_state=agent_state_dict
    )
    db_session.add(main_execution)
    db_session.commit()

    agents_data = plan.get("agents", []) if isinstance(plan, dict) else []
    # Only provision child agents for true multi-agent plans.
    # Google twin shards (calendar + mail + docs) stay on Personal Assistant.
    if len(agents_data) > 1 and not _collapse_agents_to_personal_assistant(agents_data):
        lead = manager.create_agent(
            organization_id=org_id, name="Lead Task Orchestrator",
            description="Coordinates subagents.",
            system_instructions="You are the Lead Task Orchestrator. Delegate via the delegate tool.",
            model_config={"model": os.getenv("OPENAI_MODEL_NAME", "gpt-4o"), "temperature": 0.5}
        )
        # Swap main to lead for this run
        main_execution.agent_id = lead.id
        db_session.commit()
        for agent_data in agents_data:
            sub = manager.create_agent(
                organization_id=org_id,
                name=agent_data.get("name", "Subagent"),
                description=agent_data.get("description", ""),
                system_instructions=agent_data.get("system_prompt", ""),
                model_config={"model": os.getenv("OPENAI_MODEL_NAME", "gpt-4o"), "temperature": 0.5}
            )
            db_session.add(Execution(
                organization_id=org_id, todo_id=todo.id,
                agent_id=sub.id, status="PENDING",
                parent_execution_id=main_execution.id
            ))
        db_session.commit()
    elif len(agents_data) > 1:
        logger.info(
            "Todo %s collapsing %s google-twin agents onto Personal Assistant",
            todo_id,
            len(agents_data),
        )

    main_exec_id = main_execution.id
    mode = launch_execution(main_exec_id)
    logger.info("Todo %s execution %s launch mode=%s", todo_id, main_exec_id, mode)
    return main_exec_id


def generate_plan_and_maybe_execute(
    todo_id: int,
    org_id: int,
    title: str,
    description: str,
    user_tz: str,
    user_id: int,
):
    """Background planning: auto-execute when no clarifying questions are needed."""
    from app.database.database import SessionLocal
    from plugins.orchestrator.service import OrchestratorService
    from plugins.todos.models import TODO

    db_session = SessionLocal()
    try:
        skip = out_of_workspace_reason(
            f"{title}\n{description or ''}",
            user_id=user_id,
            db=db_session,
        )
        if skip:
            todo = db_session.query(TODO).filter(TODO.id == todo_id).first()
            if todo:
                todo.status = "COMPLETED"
                todo.description = f"{skip}\n\n{(description or '').strip()}".strip()
                todo.plan_data = {"skipped": True, "reason": skip}
                db_session.commit()
            logger.info("Todo %s skipped — not actionable in workspace", todo_id)
            return

        if _can_fast_path(title, description):
            plan = _instant_plan(title, description, user_tz)
            logger.info("Todo %s using fast-path (skip orchestrator LLM)", todo_id)
        else:
            plan = OrchestratorService.generate_plan(
                org_id, title, description, user_tz,
                user_id=user_id, db_session=db_session
            )
        if isinstance(plan, dict):
            plan["user_timezone"] = user_tz

        objective = f"{title}\n{description or ''}".strip()
        try:
            from plugins.executions.review import review_plan
            plan = review_plan(objective, plan if isinstance(plan, dict) else {}, user_id=user_id, db=db_session, user_tz=user_tz)
            logger.info("Todo %s plan reviewed (ok=%s)", todo_id, plan.get("review_ok"))
        except Exception as e:
            logger.warning("Plan review skipped for todo %s: %s", todo_id, e)

        todo = db_session.query(TODO).filter(TODO.id == todo_id).first()
        if not todo:
            return

        todo.plan_data = plan
        required_inputs = plan.get("required_inputs", []) if isinstance(plan, dict) else []
        if not required_inputs:
            todo.status = "EXECUTING"
            db_session.commit()
            auto_execute_todo(todo_id, org_id, user_id, plan, user_tz, db_session)
        else:
            todo.status = "WAITING_FOR_APPROVAL"
            db_session.commit()
    except Exception as e:
        logger.exception("Background planning error for todo %s: %s", todo_id, e)
        try:
            todo = db_session.query(TODO).filter(TODO.id == todo_id).first()
            if todo and todo.status == "PLANNING":
                todo.status = "FAILED"
                todo.plan_data = {"error": str(e)}
                db_session.commit()
        except Exception:
            pass
    finally:
        db_session.close()


def start_plan_background(
    todo_id: int,
    org_id: int,
    title: str,
    description: str,
    user_tz: str,
    user_id: int,
):
    """Fire-and-forget planning thread (for tools that cannot use FastAPI BackgroundTasks)."""
    threading.Thread(
        target=generate_plan_and_maybe_execute,
        args=(todo_id, org_id, title, description or "", user_tz or "UTC", user_id),
        daemon=True,
    ).start()
