from fastapi import APIRouter, Depends, HTTPException, Header, BackgroundTasks
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from app.database.database import get_db
from app.database.models import User
from app.api.auth.auth import get_current_user
from plugins.organizations.models import OrganizationMembership
from plugins.intelligence.models import Signal

router = APIRouter(prefix="/intelligence", tags=["Intelligence"])

class ApprovalRequest(BaseModel):
    approved: bool

class PendingActionResponse(BaseModel):
    id: int
    type: str # "SIGNAL", "TODO_APPROVAL", "EXECUTION_REPLY"
    source: str
    title: str
    body: Optional[str] = None
    action_url: Optional[str] = None
    created_at: str

@router.get("/pending_actions", response_model=List[PendingActionResponse])
def list_pending_actions(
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
        
    results = []
    
    # 1. Signals
    signals = db.query(Signal).filter(
        Signal.organization_id == x_organization_id,
        Signal.user_id == current_user.id,
        Signal.is_read == False
    ).all()
    
    for s in signals:
        results.append(PendingActionResponse(
            id=s.id,
            type="SIGNAL",
            source=s.source,
            title=s.title,
            body=s.body,
            action_url=s.action_url,
            created_at=s.created_at.isoformat() if s.created_at else ""
        ))
        
    # 2. TODOs waiting for approval
    from plugins.todos.models import TODO
    pending_todos = db.query(TODO).filter(
        TODO.organization_id == x_organization_id,
        TODO.created_by == current_user.id,
        TODO.status == "WAITING_FOR_APPROVAL"
    ).all()
    
    for t in pending_todos:
        results.append(PendingActionResponse(
            id=t.id,
            type="TODO_APPROVAL",
            source="Planner AI",
            title=t.title,
            body="Your plan is ready for review.",
            action_url=f"/dashboard/todos?id={t.id}",
            created_at=t.updated_at.isoformat() if t.updated_at else t.created_at.isoformat()
        ))
        
    # 3. Executions waiting for reply
    from plugins.executions.models import Execution
    pending_execs = db.query(Execution).join(TODO, Execution.todo_id == TODO.id).filter(
        Execution.organization_id == x_organization_id,
        TODO.created_by == current_user.id,
        Execution.status == "WAITING_FOR_REPLY"
    ).all()
    
    for e in pending_execs:
        # Try to extract the last message from agent_state
        draft = "The AI is waiting for your permission or clarification to continue."
        try:
            msgs = e.agent_state.get("messages", [])
            for m in reversed(msgs):
                if m.get("role") == "assistant" or "SYSTEM" in m.get("content", ""):
                    draft = m.get("content", draft)
                    break
        except:
            pass
            
        results.append(PendingActionResponse(
            id=e.todo_id, # Link back to the parent TODO for chat
            type="EXECUTION_REPLY",
            source="Personal Assistant",
            title="Action Required: AI needs permission",
            body=draft,
            action_url=f"/dashboard/todos?id={e.todo_id}",
            created_at=e.updated_at.isoformat() if e.updated_at else e.created_at.isoformat()
        ))
        
    # Sort by created_at descending
    results.sort(key=lambda x: x.created_at, reverse=True)
    return results

@router.get("/signals")
def list_signals(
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
        
    signals = db.query(Signal).filter(
        Signal.organization_id == x_organization_id,
        Signal.user_id == current_user.id,
        Signal.is_read == False
    ).order_by(Signal.created_at.desc()).all()
    
    return signals

@router.patch("/signals/{signal_id}/read")
def mark_signal_read(
    signal_id: int,
    x_organization_id: int = Header(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    signal = db.query(Signal).filter(
        Signal.id == signal_id,
        Signal.organization_id == x_organization_id,
        Signal.user_id == current_user.id
    ).first()
    
    if not signal:
        raise HTTPException(status_code=404, detail="Signal not found")
        
    signal.is_read = True
    db.commit()
    return {"status": "success"}

@router.post("/signals/{signal_id}/approve")
def approve_signal(
    signal_id: int,
    request: ApprovalRequest,
    background_tasks: BackgroundTasks,
    x_organization_id: int = Header(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    signal = db.query(Signal).filter(
        Signal.id == signal_id,
        Signal.organization_id == x_organization_id,
        Signal.user_id == current_user.id
    ).first()
    
    if not signal:
        raise HTTPException(status_code=404, detail="Signal not found")
        
    if not request.approved:
        signal.is_read = True
        db.commit()
        return {"status": "dismissed"}
        
    # If approved, we need to execute the payload. 
    # Since this is a simple implementation, we will create a new high-priority TODO
    # and execute it immediately with the payload instructions.
    from plugins.todos.models import TODO
    from plugins.executions.models import Execution
    from plugins.agents.manager import AgentManager
    from plugins.executions.launcher import launch_execution

    new_todo = TODO(
        organization_id=x_organization_id,
        created_by=current_user.id,
        title=f"Execute Approved Signal: {signal.title}",
        description=f"Execute this payload: {signal.approval_payload}",
        status="EXECUTING"
    )
    db.add(new_todo)
    
    agent_manager = AgentManager(db)
    from plugins.agents.models import AgentDefinition
    main_agent = db.query(AgentDefinition).filter(
        AgentDefinition.user_id == current_user.id, 
        AgentDefinition.name == "Personal Assistant"
    ).first()
    
    if main_agent:
        new_todo.agent_id = main_agent.id
        
    db.commit()
    db.refresh(new_todo)
    
    main_execution = Execution(
        organization_id=x_organization_id,
        todo_id=new_todo.id,
        agent_id=main_agent.id if main_agent else None,
        status="PENDING",
        agent_state={
            "context": {
                "workflow_context": {
                    "objective": f"The user approved the following action payload. You MUST execute it immediately. Payload: {signal.approval_payload}"
                }
            }
        }
    )
    db.add(main_execution)
    
    # Mark signal as read
    signal.is_read = True
    db.commit()
    
    launch_execution(main_execution.id)
    
    return {"status": "executing", "todo_id": new_todo.id}
