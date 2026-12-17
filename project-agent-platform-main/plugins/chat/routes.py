import os
from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from app.database.database import get_db
from app.api.auth.auth import get_current_user
from app.database.models import User
from plugins.todos.models import TODO
from plugins.executions.models import Execution
from plugins.agents.models import AgentDefinition
from plugins.executions.launcher import launch_execution

router = APIRouter(prefix="/api/v1/chat", tags=["chat"])


class ChatMessageRequest(BaseModel):
    message: str


@router.get("/session")
def get_chat_session(
    x_organization_id: int = Header(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get or describe the current chat session for this user."""
    chat_todo = db.query(TODO).filter(
        TODO.organization_id == x_organization_id,
        TODO.created_by == current_user.id,
        TODO.title == "__JARVIS_CHAT_SESSION__"
    ).order_by(TODO.id.desc()).first()

    if not chat_todo:
        return {"session_id": None, "messages": [], "status": "idle", "todos": []}

    bg_todos = db.query(TODO).filter(
        TODO.organization_id == x_organization_id,
        TODO.created_by == current_user.id,
        TODO.title != "__JARVIS_CHAT_SESSION__",
        TODO.status.notin_(["COMPLETED", "FAILED"])
    ).order_by(TODO.id.desc()).limit(50).all()

    messages = []
    exec_obj = db.query(Execution).filter(
        Execution.todo_id == chat_todo.id,
        Execution.parent_execution_id == None
    ).order_by(Execution.id.desc()).first()

    if exec_obj and exec_obj.output and exec_obj.output.get("messages"):
        messages = exec_obj.output["messages"]
    elif chat_todo.plan_data and chat_todo.plan_data.get("messages"):
        messages = chat_todo.plan_data["messages"]

    return {
        "session_id": chat_todo.id,
        "status": chat_todo.status,
        "messages": messages,
        "todos": [
            {
                "id": t.id,
                "title": t.title,
                "status": t.status,
                "description": t.description,
            }
            for t in bg_todos
        ],
    }


@router.post("/message")
def send_chat_message(
    req: ChatMessageRequest,
    x_organization_id: int = Header(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Send a message to Jarvis. Creates/continues the persistent chat session."""
    from plugins.agents.manager import AgentManager

    manager = AgentManager(db)

    chat_todo = db.query(TODO).filter(
        TODO.organization_id == x_organization_id,
        TODO.created_by == current_user.id,
        TODO.title == "__JARVIS_CHAT_SESSION__"
    ).order_by(TODO.id.desc()).first()

    if not chat_todo:
        chat_todo = TODO(
            organization_id=x_organization_id,
            created_by=current_user.id,
            title="__JARVIS_CHAT_SESSION__",
            description="Persistent Jarvis conversation session",
            status="CREATED",
        )
        db.add(chat_todo)
        db.commit()
        db.refresh(chat_todo)

    # Mid-run: queue reply onto agent_state.metadata for the live runtime to pick up
    if chat_todo.status in ("EXECUTING", "PENDING", "PLANNING", "RUNNING"):
        exec_obj = db.query(Execution).filter(
            Execution.todo_id == chat_todo.id,
            Execution.parent_execution_id == None
        ).order_by(Execution.id.desc()).first()
        if exec_obj:
            meta = dict(exec_obj.agent_state or {})
            metadata = dict(meta.get("metadata") or {})
            metadata["user_reply"] = req.message
            meta["metadata"] = metadata
            exec_obj.agent_state = meta
            # Force SQLAlchemy to detect JSON mutation
            from sqlalchemy.orm.attributes import flag_modified
            flag_modified(exec_obj, "agent_state")
            db.commit()
        return {"session_id": chat_todo.id, "queued": True}

    # Resume waiting / completed / failed / integration sessions via continue_execution
    if chat_todo.status in ("WAITING_FOR_REPLY", "WAITING_FOR_INTEGRATION", "COMPLETED", "FAILED"):
        exec_obj = db.query(Execution).filter(
            Execution.todo_id == chat_todo.id,
            Execution.parent_execution_id == None
        ).order_by(Execution.id.desc()).first()
        if exec_obj and exec_obj.status in (
            "WAITING_FOR_REPLY", "WAITING_FOR_INTEGRATION", "COMPLETED", "FAILED"
        ):
            chat_todo.status = "EXECUTING"
            db.commit()
            launch_execution(exec_obj.id, continue_message=req.message)
            return {"session_id": chat_todo.id, "resumed": True}

    # Fresh start (CREATED or unknown recoverable status)
    main_agent = db.query(AgentDefinition).filter(
        AgentDefinition.user_id == current_user.id,
        AgentDefinition.name == "Personal Assistant"
    ).first()

    if not main_agent:
        main_agent = manager.create_agent(
            organization_id=x_organization_id,
            name="Personal Assistant",
            description="The user's primary AI proxy and orchestrator.",
            system_instructions="You are the user's persistent personal assistant.",
            model_config={"model": os.getenv("OPENAI_MODEL_NAME", "gpt-4o"), "temperature": 0.5}
        )
    main_agent.user_id = current_user.id
    db.commit()

    agent_state_dict = {
        "context": {
            "workflow_context": {"objective": req.message},
            "execution_context": {"system_instructions": ""},
            "organization_context": {"user_id": current_user.id},
        },
        "metadata": {}
    }

    main_execution = Execution(
        organization_id=x_organization_id,
        todo_id=chat_todo.id,
        agent_id=main_agent.id,
        status="PENDING",
        parent_execution_id=None,
        agent_state=agent_state_dict,
    )
    db.add(main_execution)
    chat_todo.status = "EXECUTING"
    chat_todo.plan_data = {"messages": [{"role": "user", "content": req.message}]}
    db.commit()

    launch_execution(main_execution.id)
    return {"session_id": chat_todo.id, "started": True}


@router.delete("/session")
def reset_chat_session(
    x_organization_id: int = Header(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Reset the chat session (start fresh)."""
    chat_todo = db.query(TODO).filter(
        TODO.organization_id == x_organization_id,
        TODO.created_by == current_user.id,
        TODO.title == "__JARVIS_CHAT_SESSION__"
    ).order_by(TODO.id.desc()).first()

    if chat_todo:
        db.query(Execution).filter(Execution.todo_id == chat_todo.id).delete()
        chat_todo.status = "CREATED"
        chat_todo.plan_data = {"messages": []}
        db.commit()

    return {"reset": True}
