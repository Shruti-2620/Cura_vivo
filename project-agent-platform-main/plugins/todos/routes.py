from fastapi import APIRouter, Depends, HTTPException, Header, BackgroundTasks
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional

from app.database.database import get_db
from app.database.models import User
from app.api.auth.auth import get_current_user
from plugins.organizations.models import OrganizationMembership
from plugins.todos.models import TODO
from plugins.todos.service import generate_plan_and_maybe_execute, auto_execute_todo
from plugins.executions.launcher import launch_execution
from plugins.executions.workspace_scope import out_of_workspace_reason

router = APIRouter(prefix="/todos", tags=["TODOs"])


class TodoCreate(BaseModel):
    title: str
    description: Optional[str] = None
    timezone: Optional[str] = "UTC"


@router.post("/")
def create_todo(
    todo_data: TodoCreate,
    background_tasks: BackgroundTasks,
    x_organization_id: int = Header(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    membership = db.query(OrganizationMembership).filter(
        OrganizationMembership.user_id == current_user.id,
        OrganizationMembership.organization_id == x_organization_id,
        OrganizationMembership.is_active == True
    ).first()

    if not membership:
        raise HTTPException(status_code=403, detail="Not authorized")

    new_todo = TODO(
        organization_id=x_organization_id,
        created_by=current_user.id,
        agent_id=None,
        title=todo_data.title,
        description=todo_data.description,
        status="PLANNING",
        plan_data=None
    )
    db.add(new_todo)
    db.commit()
    db.refresh(new_todo)

    skip = out_of_workspace_reason(
        f"{todo_data.title}\n{todo_data.description or ''}",
        user_id=current_user.id,
        db=db,
    )
    if skip:
        new_todo.status = "COMPLETED"
        new_todo.description = f"{skip}\n\n{(todo_data.description or '').strip()}".strip()
        new_todo.plan_data = {"skipped": True, "reason": skip}
        db.commit()
        db.refresh(new_todo)
        return {
            "status": "skipped",
            "todo_id": new_todo.id,
            "todo": {
                "id": new_todo.id,
                "title": new_todo.title,
                "description": new_todo.description,
                "status": new_todo.status,
                "agent_id": new_todo.agent_id,
                "plan_data": new_todo.plan_data,
                "created_at": new_todo.created_at,
                "updated_at": new_todo.updated_at,
                "output": {
                    "messages": [{"role": "assistant", "content": skip}],
                },
                "error_message": None,
            },
        }

    background_tasks.add_task(
        generate_plan_and_maybe_execute,
        new_todo.id,
        x_organization_id,
        todo_data.title,
        todo_data.description or "",
        todo_data.timezone or "UTC",
        current_user.id,
    )

    return {
        "status": "success",
        "todo_id": new_todo.id,
        "todo": {
            "id": new_todo.id,
            "title": new_todo.title,
            "description": new_todo.description,
            "status": new_todo.status,
            "agent_id": new_todo.agent_id,
            "plan_data": new_todo.plan_data,
            "created_at": new_todo.created_at,
            "updated_at": new_todo.updated_at,
            "output": None,
            "error_message": None,
        },
    }


class ApproveRequest(BaseModel):
    answers: dict = {}


@router.post("/{todo_id}/approve")
def approve_todo(
    todo_id: int,
    request: ApproveRequest,
    x_organization_id: int = Header(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    membership = db.query(OrganizationMembership).filter(
        OrganizationMembership.user_id == current_user.id,
        OrganizationMembership.organization_id == x_organization_id,
        OrganizationMembership.is_active == True
    ).first()

    if not membership:
        raise HTTPException(status_code=403, detail="Not authorized")

    todo = db.query(TODO).filter(
        TODO.id == todo_id,
        TODO.organization_id == x_organization_id,
        TODO.created_by == current_user.id
    ).first()
    if not todo:
        raise HTTPException(status_code=404, detail="TODO not found")

    if todo.status != "WAITING_FOR_APPROVAL":
        # Recover todos wrongly failed by orphan heal while approval was pending
        from plugins.executions.models import Execution as _Ex

        bad = (
            db.query(_Ex)
            .filter(
                _Ex.todo_id == todo.id,
                _Ex.parent_execution_id == None,  # noqa: E711
                _Ex.status == "FAILED",
                _Ex.error_message.ilike("%Orphan RUNNING: todo already WAITING_FOR_APPROVAL%"),
            )
            .order_by(_Ex.id.desc())
            .first()
        )
        if bad and todo.status == "FAILED":
            todo.status = "WAITING_FOR_APPROVAL"
            bad.status = "WAITING_FOR_APPROVAL"
            bad.error_message = None
            db.commit()
        else:
            raise HTTPException(status_code=400, detail="TODO is not waiting for approval")

    from plugins.executions.models import Execution

    # Mid-run agent approval (request_approval tool) → continue same execution
    exec_obj = db.query(Execution).filter(
        Execution.todo_id == todo.id,
        Execution.parent_execution_id == None,  # noqa: E711
    ).order_by(Execution.id.desc()).first()

    if exec_obj and (
        exec_obj.status == "WAITING_FOR_APPROVAL"
        or (
            exec_obj.status == "FAILED"
            and "WAITING_FOR_APPROVAL" in (exec_obj.error_message or "")
        )
    ):
        if exec_obj.status == "FAILED":
            exec_obj.status = "WAITING_FOR_APPROVAL"
            exec_obj.error_message = None
        answers_text = ""
        if request.answers:
            answers_text = "\n".join([f"- {k}: {v}" for k, v in request.answers.items()])
        msg = "Approved. Proceed with the proposed actions."
        if answers_text:
            msg += f"\n\nAdditional details from owner:\n{answers_text}"
        todo.status = "EXECUTING"
        db.commit()
        launch_execution(exec_obj.id, continue_message=msg)
        return {"status": "success", "message": "Approval received; execution continued"}

    # Pre-execution plan approval (orchestrator required_inputs)
    plan = dict(todo.plan_data or {}) if isinstance(todo.plan_data, dict) else {}
    user_tz = plan.get("user_timezone", "UTC")

    objective = todo.title
    if request.answers:
        answers_text = "\n".join([f"- {k}: {v}" for k, v in request.answers.items()])
        objective = f"{todo.title}\n\nUser provided clarifications:\n{answers_text}"
        plan["answers"] = request.answers
        todo.plan_data = plan

    todo.status = "EXECUTING"
    db.commit()

    auto_execute_todo(
        todo.id,
        x_organization_id,
        current_user.id,
        plan,
        user_tz,
        db,
        objective_override=objective,
    )

    return {"status": "success", "message": "Plan approved and execution started"}


class ReplyRequest(BaseModel):
    message: str


@router.post("/{todo_id}/reply")
def reply_todo(
    todo_id: int,
    request: ReplyRequest,
    x_organization_id: int = Header(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    membership = db.query(OrganizationMembership).filter(
        OrganizationMembership.user_id == current_user.id,
        OrganizationMembership.organization_id == x_organization_id,
        OrganizationMembership.is_active == True
    ).first()

    if not membership:
        raise HTTPException(status_code=403, detail="Not authorized")

    todo = db.query(TODO).filter(
        TODO.id == todo_id,
        TODO.organization_id == x_organization_id,
        TODO.created_by == current_user.id
    ).first()
    if not todo:
        raise HTTPException(status_code=404, detail="TODO not found")

    if todo.status not in ["WAITING_FOR_REPLY", "WAITING_FOR_INTEGRATION", "FAILED", "COMPLETED"]:
        raise HTTPException(status_code=400, detail="TODO is not waiting for reply")

    from plugins.executions.models import Execution
    exec_obj = db.query(Execution).filter(
        Execution.todo_id == todo.id,
        Execution.parent_execution_id == None
    ).order_by(Execution.id.desc()).first()
    if not exec_obj or exec_obj.status not in ["WAITING_FOR_REPLY", "WAITING_FOR_INTEGRATION", "FAILED", "COMPLETED"]:
        raise HTTPException(status_code=400, detail="Execution is not waiting for reply")

    todo.status = "EXECUTING"
    db.commit()
    launch_execution(exec_obj.id, continue_message=request.message)

    return {"status": "success", "message": "Reply sent and execution continued"}


@router.get("/")
def list_todos(
    x_organization_id: int = Header(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    membership = db.query(OrganizationMembership).filter(
        OrganizationMembership.user_id == current_user.id,
        OrganizationMembership.organization_id == x_organization_id,
        OrganizationMembership.is_active == True
    ).first()

    if not membership:
        raise HTTPException(status_code=403, detail="Not authorized")

    todos = db.query(TODO).filter(
        TODO.organization_id == x_organization_id,
        TODO.created_by == current_user.id,
        TODO.title != "__JARVIS_CHAT_SESSION__",
        ~TODO.title.like("__GMAIL_DEDUP__(%"),
    ).order_by(TODO.id.desc()).all()
    from plugins.executions.models import Execution

    if not todos:
        return []

    todo_ids = [t.id for t in todos]
    executions = db.query(Execution).filter(
        Execution.todo_id.in_(todo_ids),
        Execution.parent_execution_id == None
    ).order_by(Execution.todo_id, Execution.id.desc()).all()

    exec_map = {}
    for ex in executions:
        if ex.todo_id not in exec_map:
            exec_map[ex.todo_id] = ex

    result = []
    healed = False
    import os
    from datetime import datetime, timezone, timedelta
    stale_min = int(os.getenv("EXECUTION_STALE_MINUTES", "12"))
    now = datetime.now(timezone.utc)

    # Periodic orphan sweep (throttled) so PLANNING cannot sit forever behind zombies
    try:
        from plugins.executions.orphan_heal import heal_orphaned_executions
        import time as _time

        _last = getattr(list_todos, "_last_orphan_heal", 0.0)
        if _time.time() - _last > 30:
            list_todos._last_orphan_heal = _time.time()
            heal_orphaned_executions()
            db.expire_all()
            todos = db.query(TODO).filter(
                TODO.organization_id == x_organization_id,
                TODO.created_by == current_user.id,
                TODO.title != "__JARVIS_CHAT_SESSION__",
                ~TODO.title.like("__GMAIL_DEDUP__(%"),
            ).order_by(TODO.id.desc()).all()
            todo_ids = [t.id for t in todos]
            executions = db.query(Execution).filter(
                Execution.todo_id.in_(todo_ids),
                Execution.parent_execution_id == None
            ).order_by(Execution.todo_id, Execution.id.desc()).all()
            exec_map = {}
            for ex in executions:
                if ex.todo_id not in exec_map:
                    exec_map[ex.todo_id] = ex
    except Exception:
        pass

    for t in todos:
        exec_obj = exec_map.get(t.id)
        # Derive UI status from live execution so PLANNING never sticks after launch
        status = t.status
        if exec_obj:
            # Heal zombie RUNNING/EXECUTING (crashed thread / hung docker / never finalized)
            if exec_obj.status == "RUNNING":
                updated = exec_obj.updated_at or exec_obj.created_at or t.updated_at
                orphan_min = int(os.getenv("EXECUTION_ORPHAN_MINUTES", "2"))
                if updated is not None:
                    if updated.tzinfo is None:
                        updated = updated.replace(tzinfo=timezone.utc)
                    age = now - updated
                    out = exec_obj.output if isinstance(exec_obj.output, dict) else {}
                    msgs = out.get("messages") or []
                    no_progress = not msgs
                    if (no_progress and age > timedelta(minutes=orphan_min)) or (
                        age > timedelta(minutes=stale_min)
                    ):
                        exec_obj.status = "FAILED"
                        exec_obj.error_message = (
                            exec_obj.error_message
                            or (
                                f"Orphan RUNNING: no progress after {orphan_min}m"
                                if no_progress
                                else f"Stale execution healed after {stale_min}m with no completion"
                            )
                        )
                        if t.status in ("EXECUTING", "PENDING", "PLANNING", "RUNNING"):
                            t.status = "FAILED"
                        status = "FAILED"
                        healed = True

            if exec_obj.status == "RUNNING":
                status = "EXECUTING"
            elif exec_obj.status in (
                "COMPLETED",
                "FAILED",
                "WAITING_FOR_REPLY",
                "WAITING_FOR_INTEGRATION",
                "WAITING_FOR_APPROVAL",
            ):
                status = exec_obj.status
            elif exec_obj.status in ("PENDING", "RETRYING"):
                # Still on the queue — do not pretend we are mid-LLM ("thinking" timer)
                status = "PLANNING"
                if t.status in ("EXECUTING", "PENDING", "RUNNING"):
                    t.status = "PLANNING"
                    healed = True

            # Todo stuck EXECUTING but execution already finished
            if t.status in ("EXECUTING", "PENDING", "PLANNING") and exec_obj.status in (
                "COMPLETED",
                "FAILED",
                "WAITING_FOR_REPLY",
                "WAITING_FOR_INTEGRATION",
                "WAITING_FOR_APPROVAL",
            ):
                t.status = exec_obj.status
                status = exec_obj.status
                healed = True

            # Heal false WAIT_REPLY: agent already delivered a final answer (no question)
            if status == "WAITING_FOR_REPLY" and isinstance(exec_obj.output, dict):
                final = ""
                resp = exec_obj.output.get("response") or {}
                if isinstance(resp, dict):
                    final = (resp.get("final_response") or "").strip()
                if not final:
                    msgs = exec_obj.output.get("messages") or []
                    for m in reversed(msgs):
                        if m.get("role") == "assistant" and isinstance(m.get("content"), str):
                            c = m["content"].strip()
                            if c and not c.startswith("Executing ") and "🤔" not in c:
                                final = c
                                break
                if final and len(final) > 40 and "?" not in final[-120:]:
                    lowered = final.lower()
                    if not any(
                        p in lowered
                        for p in ("please reply", "let me know", "should i", "do you want", "confirm")
                    ):
                        status = "COMPLETED"
                        if t.status == "WAITING_FOR_REPLY":
                            t.status = "COMPLETED"
                            healed = True
                        if exec_obj.status == "WAITING_FOR_REPLY":
                            exec_obj.status = "COMPLETED"
                            healed = True

        output = exec_obj.output if exec_obj else None
        if not output and isinstance(t.plan_data, dict) and t.plan_data.get("skipped") and t.plan_data.get("reason"):
            output = {"messages": [{"role": "assistant", "content": t.plan_data["reason"]}]}

        result.append({
            "id": t.id,
            "title": t.title,
            "description": t.description,
            "status": status,
            "agent_id": t.agent_id,
            "plan_data": t.plan_data,
            "created_at": t.created_at,
            "updated_at": t.updated_at,
            "output": output,
            "error_message": exec_obj.error_message if exec_obj else None
        })

    if healed:
        try:
            db.commit()
        except Exception:
            db.rollback()

    return result
