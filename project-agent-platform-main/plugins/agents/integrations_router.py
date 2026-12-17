from fastapi import APIRouter, Depends, HTTPException, Header
from sqlalchemy.orm import Session
from app.database.database import get_db
from app.api.auth.auth import get_current_user
from plugins.organizations.models import OrganizationMembership
from plugins.agents.nango_client import NangoClient
from pydantic import BaseModel
from typing import List
import httpx
import os

router = APIRouter(prefix="/api/v1/integrations", tags=["Integrations"])

class IntegrationResponse(BaseModel):
    id: str
    integration_type: str
    name: str
    needs_reauth: bool = False

class SessionRequest(BaseModel):
    nangoKey: str

class ProviderResponse(BaseModel):
    provider_config_key: str
    name: str
    ui_type: str
    icon: str
    color: str
    description: str
    supported_webhooks: List[str] = []

@router.get("/providers", response_model=List[ProviderResponse])
def get_available_providers(db: Session = Depends(get_db)):
    """Fetch dynamically synced providers from the database."""
    from plugins.agents.models import IntegrationProvider
    providers = db.query(IntegrationProvider).filter(IntegrationProvider.is_active == True).all()
    
    results = []
    for p in providers:
        webhooks = []
        if p.provider_config_key == "google":
            webhooks = ["gmail"]
        elif p.provider_config_key == "slack":
            webhooks = ["messages", "mentions"]
            
        results.append(ProviderResponse(
            provider_config_key=p.provider_config_key,
            name=p.name,
            ui_type=p.ui_type,
            icon=p.icon or "🔗",
            color=p.color or "from-gray-500 to-gray-600",
            description=p.description or "",
            supported_webhooks=webhooks
        ))
    return results

@router.post("/session")
def create_session(
    req: SessionRequest,
    x_organization_id: int = Header(...),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """Create a secure, short-lived session token for Nango frontend auth."""
    membership = db.query(OrganizationMembership).filter(
        OrganizationMembership.user_id == current_user.id,
        OrganizationMembership.organization_id == x_organization_id,
        OrganizationMembership.is_active == True
    ).first()
    if not membership:
        raise HTTPException(status_code=403, detail="Not authorized")

    nango = NangoClient()
    try:
        token = nango.create_session(req.nangoKey, str(current_user.id))
        return {"token": token}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/", response_model=List[IntegrationResponse])
def get_user_integrations(
    x_organization_id: int = Header(...),
    db: Session = Depends(get_db), 
    current_user = Depends(get_current_user)
):
    """Fetch all active integrations from Nango for the user's organization."""
    membership = db.query(OrganizationMembership).filter(
        OrganizationMembership.user_id == current_user.id,
        OrganizationMembership.organization_id == x_organization_id,
        OrganizationMembership.is_active == True
    ).first()
    if not membership:
        raise HTTPException(status_code=403, detail="Not authorized")

    nango = NangoClient()
    nango_conns = nango.list_connections(str(current_user.id))
    
    # Fetch all Nango configs to compare required scopes
    configs = nango.get_configs()
    config_map = {c.get("unique_key"): c for c in configs}
    
    from plugins.agents.models import IntegrationProvider
    db_providers = db.query(IntegrationProvider).all()
    provider_map = {p.provider_config_key: p for p in db_providers}
    
    results = []
    seen_providers = set()
    
    for conn in nango_conns:
        provider_key = conn.get("provider_config_key") or conn.get("provider", "")
        if provider_key in seen_providers:
            continue
            
        seen_providers.add(provider_key)
        db_provider = provider_map.get(provider_key)
        
        ui_type = db_provider.ui_type if db_provider else provider_key
        name = db_provider.name if db_provider else f"{provider_key.capitalize()} Account"
        
        # Check Scope Drift
        needs_reauth = False
        config = config_map.get(provider_key)
        if config:
            # The scopes configured in the dashboard (what we WANT)
            required_scopes = set(config.get("oauth_scopes", []))
            
            # The scopes currently granted on the connection (what we HAVE)
            # Nango typically stores this in credentials.scope (space separated string) or credentials.scopes (list)
            creds = conn.get("credentials", {})
            granted_scopes_raw = creds.get("scope", "")
            
            if isinstance(granted_scopes_raw, str):
                granted_scopes = set(granted_scopes_raw.split(" "))
            elif isinstance(granted_scopes_raw, list):
                granted_scopes = set(granted_scopes_raw)
            else:
                granted_scopes = set()
            
            # If there are any required scopes that are NOT in the granted scopes
            # Note: some providers like Slack might use comma separated, but Google uses space separated.
            # A simple intersection check might fail if formatting differs, but let's try strict subset.
            # Since some default scopes might be added implicitly, we just check if required is a subset.
            if required_scopes and not required_scopes.issubset(granted_scopes):
                # Check if it's just formatting differences, if not, flag it.
                # Actually, some APIs like Google return scopes exactly as requested.
                missing = required_scopes - granted_scopes
                if missing:
                    needs_reauth = True
        
        results.append({
            "id": str(conn.get("id")),
            "integration_type": ui_type,
            "name": name,
            "needs_reauth": needs_reauth
        })
        
    return results

@router.delete("/{provider_config_key}")
def delete_integration(
    provider_config_key: str, 
    x_organization_id: int = Header(...),
    db: Session = Depends(get_db), 
    current_user = Depends(get_current_user)
):
    """Remove a connection from Nango."""
    membership = db.query(OrganizationMembership).filter(
        OrganizationMembership.user_id == current_user.id,
        OrganizationMembership.organization_id == x_organization_id,
        OrganizationMembership.is_active == True
    ).first()
    if not membership:
        raise HTTPException(status_code=403, detail="Not authorized")

    nango = NangoClient()
    user_key = str(current_user.id)
    org_key = str(x_organization_id)
    try:
        # Bypass cache so we don't retry-delete a connection already removed.
        user_conns = nango.list_connections(user_key, bypass_cache=True)
        org_conns = nango.list_connections(org_key, bypass_cache=True)
        # Merge both end-user ids (session may have used user or org).
        seen = set()
        connections = []
        for c in user_conns + org_conns:
            cid = c.get("connection_id") or c.get("id")
            if cid in seen:
                continue
            seen.add(cid)
            connections.append(c)

        target_connections = [
            c for c in connections
            if c.get("provider_config_key") == provider_config_key or c.get("provider") == provider_config_key
        ]

        if not target_connections:
            nango.invalidate_list_cache(user_key, org_key)
            return {"status": "success", "detail": "already disconnected"}

        errors = []
        for conn in target_connections:
            real_conn_id = conn.get("connection_id")
            if not real_conn_id:
                continue
            url = (
                f"{nango.base_url}/connection/{real_conn_id}"
                f"?provider_config_key={provider_config_key}"
            )
            response = httpx.delete(
                url, headers={"Authorization": f"Bearer {nango.secret_key}"}, timeout=15.0
            )
            # 404/410 = already gone — treat as success so UI can clear.
            if response.status_code not in (200, 204, 404, 410):
                errors.append(f"{response.status_code}: {response.text[:300]}")

        nango.invalidate_list_cache(user_key, org_key)
        nango.invalidate_token_cache(provider_config_key)

        if errors:
            raise HTTPException(
                status_code=400,
                detail=f"Failed to delete from Nango: {'; '.join(errors)}",
            )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    return {"status": "success"}

@router.post("/sync")
async def sync_intelligence(
    x_organization_id: int = Header(...),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """Trigger the Intelligence Engine to discover new connections and spawn the Architect."""
    import asyncio
    from plugins.intelligence.__init__ import provision_intelligence_monitors
    
    # We fire and forget this task so the UI doesn't hang
    asyncio.create_task(provision_intelligence_monitors())
    
    return {"status": "syncing"}

import json
from typing import Dict, Any

class PreferencesUpdate(BaseModel):
    custom_instructions: Dict[str, Any]

@router.get("/{provider_config_key}/preferences")
def get_integration_preferences(
    provider_config_key: str,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    from plugins.intelligence.discovery import IntegrationDiscovery
    discovery = db.query(IntegrationDiscovery).filter(
        IntegrationDiscovery.user_id == current_user.id,
        IntegrationDiscovery.provider_name == provider_config_key
    ).first()
    
    prefs = {}
    if discovery and discovery.custom_instructions:
        try:
            prefs = json.loads(discovery.custom_instructions)
        except json.JSONDecodeError:
            # Handle legacy string format
            prefs = {"gmail": {"enabled": True, "instructions": discovery.custom_instructions}}
            
    # Dynamically inject available webhooks based on active watch channels
    active_webhooks = {}
    if provider_config_key == "google":
        from plugins.providers.google.models import GoogleWatchChannel
        channels = db.query(GoogleWatchChannel).filter(
            GoogleWatchChannel.user_id == current_user.id
        ).all()
        
        for ch in channels:
            service = ch.service_name
            if service not in active_webhooks:
                # If they already had a preference saved for it, use it. Otherwise default to enabled=True.
                existing_pref = prefs.get(service, {"enabled": True, "instructions": ""})
                active_webhooks[service] = existing_pref
                
    # If it's a non-Google provider or they have no channels, just return their raw prefs
    # If they have channels, we only return the ones that are actually registered
    final_prefs = active_webhooks if active_webhooks else prefs
    
    return {
        "custom_instructions": final_prefs
    }

@router.put("/{provider_config_key}/preferences")
def update_integration_preferences(
    provider_config_key: str,
    payload: PreferencesUpdate,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    from plugins.intelligence.discovery import IntegrationDiscovery
    discovery = db.query(IntegrationDiscovery).filter(
        IntegrationDiscovery.user_id == current_user.id,
        IntegrationDiscovery.provider_name == provider_config_key
    ).first()
    
    json_str = json.dumps(payload.custom_instructions)
    
    if not discovery:
        discovery = IntegrationDiscovery(
            user_id=current_user.id,
            provider_name=provider_config_key,
            custom_instructions=json_str
        )
        db.add(discovery)
    else:
        discovery.custom_instructions = json_str
        
    db.commit()
    return {"status": "success", "custom_instructions": payload.custom_instructions}


# -------------------------------------------------------------
# Channel Monitor Endpoints (what services are being watched)
# -------------------------------------------------------------

SERVICE_META = {
    "gmail": {"label": "Gmail Inbox", "description": "Monitors inbox for new emails and triggers automations", "icon": "??"},
    "drive": {"label": "Google Drive", "description": "Monitors Drive for file changes, shares, and uploads", "icon": "??"},
    "calendar": {"label": "Google Calendar", "description": "Monitors events, invites, and schedule changes", "icon": "??"},
    "classroom_courses": {"label": "Classroom: Courses", "description": "Monitors course roster and course updates", "icon": "??"},
    "classroom_coursework": {"label": "Classroom: Assignments", "description": "Monitors new assignments and due date changes", "icon": "??"},
    "classroom_announcements": {"label": "Classroom: Announcements", "description": "Monitors teacher announcements across courses", "icon": "??"},
}


@router.get("/{provider_config_key}/channels")
def get_provider_channels(
    provider_config_key: str,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    from plugins.providers.google.models import GoogleWatchChannel
    channels = db.query(GoogleWatchChannel).filter(
        GoogleWatchChannel.user_id == current_user.id
    ).all()
    result = []
    for ch in channels:
        meta = SERVICE_META.get(ch.service_name, {
            "label": ch.service_name.replace("_", " ").title(),
            "description": f"Monitors {ch.service_name} for changes",
            "icon": "??",
        })
        result.append({
            "id": ch.id,
            "service_name": ch.service_name,
            "label": meta["label"],
            "description": meta["description"],
            "icon": meta["icon"],
            "is_active": ch.is_active,
            "expires_at": ch.expires_at.isoformat() if ch.expires_at else None,
        })
    return result


@router.patch("/{provider_config_key}/channels/{channel_id}")
def toggle_provider_channel(
    provider_config_key: str,
    channel_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    from plugins.providers.google.models import GoogleWatchChannel
    channel = db.query(GoogleWatchChannel).filter(
        GoogleWatchChannel.id == channel_id,
        GoogleWatchChannel.user_id == current_user.id
    ).first()
    if not channel:
        raise HTTPException(status_code=404, detail="Channel not found")
    channel.is_active = not channel.is_active
    db.commit()
    return {"id": channel.id, "service_name": channel.service_name, "is_active": channel.is_active}
