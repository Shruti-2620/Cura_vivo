from fastapi import APIRouter, Depends, HTTPException, Header
from sqlalchemy.orm import Session
from app.database.database import get_db
from app.database.models import User
from plugins.organizations.models import Organization, OrganizationMembership, OrganizationRole
from app.api.auth.auth import get_current_user
from pydantic import BaseModel
from typing import List

router = APIRouter(prefix="/organizations", tags=["Organizations"])

class OrganizationCreate(BaseModel):
    name: str
    description: str | None = None

@router.post("/")
def create_organization(
    org_data: OrganizationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    H-001: Tenancy setup. Creates an organization and assigns the creator as admin.
    """
    # Create org
    org = Organization(name=org_data.name, description=org_data.description)
    db.add(org)
    db.flush() # Get ID
    
    # Ensure admin role exists for this org
    admin_role = OrganizationRole(organization_id=org.id, name="admin", permissions="*")
    db.add(admin_role)
    db.flush()
    
    # Assign membership (H-002)
    membership = OrganizationMembership(
        organization_id=org.id,
        user_id=current_user.id,
        role_id=admin_role.id
    )
    db.add(membership)
    db.commit()
    
    return {"status": "success", "organization_id": org.id}

@router.get("/")
def list_organizations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    memberships = db.query(OrganizationMembership).filter(
        OrganizationMembership.user_id == current_user.id,
        OrganizationMembership.is_active == True
    ).all()
    
    return [
        {"id": m.organization_id, "name": m.organization.name} for m in memberships
    ]
