from fastapi import APIRouter, Depends, HTTPException, Header
from sqlalchemy.orm import Session
from app.database.database import get_db
from app.database.models import User
from plugins.organizations.models import OrganizationMembership
from app.api.auth.auth import get_current_user
from plugins.organizations.authorization import get_current_user_membership, RoleChecker
from plugins.agents.manager import AgentManager
from pydantic import BaseModel

router = APIRouter(prefix="/agents", tags=["Agents"])

class AgentCreate(BaseModel):
    name: str
    description: str | None = None
    system_prompt: str
    model_config: dict = {}

@router.post("/")
async def create_agent(
    agent: AgentCreate,
    db: Session = Depends(get_db),
    membership: OrganizationMembership = Depends(RoleChecker(["admin", "agent_manager"]))
):
    manager = AgentManager(db)
    new_agent = manager.create_agent(
        organization_id=membership.organization_id,
        name=agent.name,
        description=agent.description,
        system_prompt=agent.system_prompt,
        model_config=agent.model_config
    )
    return {"status": "success", "agent_id": new_agent.id}

class AssignPermissions(BaseModel):
    tool_ids: list[str] = []
    knowledge_base_ids: list[int] = []

@router.post("/{agent_id}/permissions")
async def assign_agent_permissions(
    agent_id: int,
    permissions: AssignPermissions,
    db: Session = Depends(get_db),
    membership: OrganizationMembership = Depends(RoleChecker(["admin", "agent_manager"]))
):
    manager = AgentManager(db)
    
    if permissions.tool_ids:
        manager.assign_tools(agent_id, membership.organization_id, permissions.tool_ids)
        
    if permissions.knowledge_base_ids:
        manager.assign_knowledge(agent_id, membership.organization_id, permissions.knowledge_base_ids)

    return {"status": "success", "message": "Permissions updated"}

@router.get("/")
async def list_agents(
    x_organization_id: int = Header(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Verify user has access to this organization
    membership = db.query(OrganizationMembership).filter(
        OrganizationMembership.user_id == current_user.id,
        OrganizationMembership.organization_id == x_organization_id,
        OrganizationMembership.is_active == True
    ).first()
    
    if not membership:
        raise HTTPException(status_code=403, detail="Not authorized to access this organization's agents")
        
    from plugins.agents.models import AgentDefinition
    from plugins.executions.models import Execution
    from plugins.todos.models import TODO
    
    agents = db.query(AgentDefinition).filter(
        AgentDefinition.organization_id == x_organization_id,
        AgentDefinition.is_active == True
    ).all()
    
    result = []
    for agent in agents:
        exec_obj = db.query(Execution).filter(Execution.agent_id == agent.id).first()
        todo_title = "Global / Unassigned"
        if exec_obj and exec_obj.todo:
            todo_title = exec_obj.todo.title
            
        result.append({
            "id": agent.id,
            "name": agent.name,
            "description": agent.description,
            "system_instructions": agent.system_instructions,
            "model_config": agent.model_config,
            "todo_title": todo_title
        })
        
    return result
