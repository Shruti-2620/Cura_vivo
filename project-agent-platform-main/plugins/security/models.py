from sqlalchemy import Column, Integer, String, Boolean, ForeignKey, DateTime, Text, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import uuid
from app.database.database import Base

def generate_uuid():
    return str(uuid.uuid4())

class Permission(Base):
    """
    H-022 Permission Model: Atomic authorization capabilities.
    """
    __tablename__ = "permissions"
    
    id = Column(String, primary_key=True, index=True, default=generate_uuid)
    name = Column(String, nullable=False)
    code = Column(String, unique=True, index=True, nullable=False) # e.g. workflow.execute
    description = Column(Text, nullable=True)
    resource = Column(String, nullable=False) # e.g. workflow, agent, execution
    action = Column(String, nullable=False)   # e.g. execute, read, update
    scope = Column(String, nullable=False)    # e.g. global, organization, project
    is_active = Column(Boolean, default=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

class Role(Base):
    """
    Groups permissions for users/subjects.
    """
    __tablename__ = "roles"
    
    id = Column(String, primary_key=True, index=True, default=generate_uuid)
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
class RolePermission(Base):
    __tablename__ = "role_permissions"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    role_id = Column(String, ForeignKey("roles.id", ondelete="CASCADE"), nullable=False)
    permission_id = Column(String, ForeignKey("permissions.id", ondelete="CASCADE"), nullable=False)

class Credential(Base):
    """
    H-021 Credential Model: User-owned centralized credentials.
    """
    __tablename__ = "credentials"
    
    id = Column(String, primary_key=True, index=True, default=generate_uuid)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    
    name = Column(String, nullable=False)
    type = Column(String, nullable=False)      # e.g. browser_login, oauth2, api_key
    provider = Column(String, nullable=True)   # External system, e.g. Salesforce
    description = Column(Text, nullable=True)
    
    connection_config = Column(JSON, default={}) # Non-secret config (URL, tenant)
    secret_reference = Column(String, nullable=False) # Reference to secure secret store (never the raw secret)
    
    status = Column(String, default="ACTIVE")
    expires_at = Column(DateTime(timezone=True), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    user = relationship("User")
