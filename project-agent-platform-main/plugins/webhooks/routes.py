from fastapi import APIRouter, Request, HTTPException, Header, BackgroundTasks
import hmac
import hashlib
import os
import json
import base64
import logging
from pydantic import BaseModel
logger = logging.getLogger("webhooks")
from plugins.intelligence.__init__ import provision_intelligence_monitors
from app.database.database import SessionLocal
from app.database.models import User
from plugins.organizations.models import OrganizationMembership
from plugins.todos.models import TODO
from plugins.executions.models import Execution
from plugins.executions.launcher import launch_execution
from plugins.agents.models import AgentDefinition
from plugins.providers.registry import ProviderRegistry
import asyncio

router = APIRouter(prefix="/webhooks", tags=["Webhooks"])


def attach_provider_routers() -> int:
    """Mount provider-specific webhook routers (call from init_plugin after providers register)."""
    attached = 0
    seen: set[int] = set()
    for provider_router in ProviderRegistry.get_all_routers():
        rid = id(provider_router)
        if rid in seen:
            continue
        seen.add(rid)
        router.include_router(provider_router)
        attached += 1
        logger.info("Attached provider webhook router (%s routes)", len(provider_router.routes))
    return attached


def verify_nango_signature(signature: str, payload: bytes) -> bool:
    secret_key = os.getenv("NANGO_SECRET_KEY")
    if not secret_key:
        return False
        
    expected_signature = hmac.new(
        key=secret_key.encode('utf-8'),
        msg=payload,
        digestmod=hashlib.sha256
    ).hexdigest()
    
    return hmac.compare_digest(expected_signature, signature)

@router.post("/nango")
async def nango_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    nango_signature: str = Header(None)
):
    payload = await request.body()
    try:
        data = json.loads(payload)
        event_type = data.get("operation")
        
        logger.info(f"Received Nango webhook: {event_type}")
        
        if event_type == "auth.created" or event_type == "sync.completed":
            logger.info("Triggering Intelligence Engine from Nango Webhook")
            background_tasks.add_task(provision_intelligence_monitors)
            
        return {"status": "success"}
    except Exception as e:
        logger.error(f"Error processing webhook: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/generic/{provider}")
async def generic_webhook(
    provider: str,
    request: Request,
    background_tasks: BackgroundTasks
):
    """
    Generic webhook receiver for any integration that doesn't have a specific override.
    It dumps the raw JSON into the database and wakes up the Personal Assistant to process it autonomously.
    """
    try:
        payload = await request.body()
        data_str = payload.decode('utf-8')
        
        logger.info(f"Received Generic Webhook for {provider}")
        
        # In a real implementation, we would extract an identifier (like email or user ID) 
        # from the generic webhook to find the user. For now, we just log it.
        # The AI Architect should have set this up to include a query param `?user_id=X`.
        user_id = request.query_params.get("user_id")
        
        if user_id:
            background_tasks.add_task(process_generic_webhook, user_id, provider, data_str)
            
        return {"status": "success"}
    except Exception as e:
        logger.error(f"Failed to process generic webhook: {e}")
        raise HTTPException(status_code=400, detail="Invalid payload")

async def process_generic_webhook(user_id: str, provider: str, payload_str: str):
    db = SessionLocal()
    try:
        membership = db.query(OrganizationMembership).filter(
            OrganizationMembership.user_id == int(user_id),
            OrganizationMembership.is_active == True
        ).first()
        if not membership:
            return
            
        agent = db.query(AgentDefinition).filter(
            AgentDefinition.user_id == int(user_id),
            AgentDefinition.name == "Personal Assistant"
        ).first()
        if not agent:
            return
            
        objective = (
            f"A generic webhook just fired for `{provider}`.\n"
            f"Here is the raw payload:\n```json\n{payload_str}\n```\n"
            f"Figure out what this event means and take appropriate background action (e.g., use `execute_python` to fetch more data or make updates)."
        )
        
        todo = TODO(
            organization_id=membership.organization_id,
            created_by=int(user_id),
            title=f"Incoming Webhook: {provider}",
            description=objective,
            status="EXECUTING",
            agent_id=agent.id
        )
        db.add(todo)
        db.commit()
        db.refresh(todo)
        
        execution = Execution(
            organization_id=membership.organization_id,
            todo_id=todo.id,
            agent_id=agent.id,
            status="PENDING",
            agent_state={"context": {"workflow_context": {"objective": objective}}}
        )
        db.add(execution)
        db.commit()
        db.refresh(execution)
        
        launch_execution(execution.id)
    except Exception as e:
        logger.error(f"Error in generic webhook background task: {e}")
    finally:
        db.close()

