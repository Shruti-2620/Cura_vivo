from fastapi import Depends, HTTPException, Header
from sqlalchemy.orm import Session
from app.database.database import get_db
from app.api.auth.auth import get_current_user
from app.database.models import User
from plugins.organizations.models import OrganizationMembership, OrganizationRole
import json

async def get_current_user_membership(
    organization_id: int = Header(..., alias="X-Organization-Id"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> OrganizationMembership:
    """
    Dependency to ensure the user is part of the organization specified in the header.
    Returns their membership record.
    """
    membership = db.query(OrganizationMembership).filter(
        OrganizationMembership.user_id == current_user.id,
        OrganizationMembership.organization_id == organization_id,
        OrganizationMembership.is_active == True
    ).first()

    if not membership:
        raise HTTPException(status_code=403, detail="Not authorized to access this organization")
    
    return membership

class RoleChecker:
    """
    H-046: Advanced RBAC implementation.
    Checks if a user's role within an organization allows an action.
    """
    def __init__(self, allowed_roles: list[str]):
        self.allowed_roles = allowed_roles

    def __call__(self, membership: OrganizationMembership = Depends(get_current_user_membership), db: Session = Depends(get_db)):
        role = db.query(OrganizationRole).filter(OrganizationRole.id == membership.role_id).first()
        if not role or role.name not in self.allowed_roles:
            raise HTTPException(status_code=403, detail="Role not permitted for this action")
        return membership
