from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Text, JSON, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import uuid
from app.database.database import Base

def generate_uuid():
    return str(uuid.uuid4())

class Tool(Base):
    """
    H-020 Tool Model: Canonical identity and metadata for a capability.
    """
    __tablename__ = "tools"
    
    id = Column(String, primary_key=True, index=True, default=generate_uuid)
    name = Column(String, unique=True, index=True, nullable=False)
    description = Column(Text, nullable=False)
    category = Column(String, nullable=False)
    
    provider_type = Column(String, nullable=False) # COMPOSIO, MCP, BROWSER, NATIVE
    provider_reference = Column(String, nullable=False)
    
    input_schema = Column(JSON, default={})
    output_schema = Column(JSON, default={})
    
    status = Column(String, default="ACTIVE")
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

class ToolVersion(Base):
    """
    Version-specific contract and implementation reference.
    """
    __tablename__ = "tool_versions"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    tool_id = Column(String, ForeignKey("tools.id", ondelete="CASCADE"), nullable=False)
    version = Column(String, nullable=False)
    status = Column(String, default="ACTIVE")
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    tool = relationship("Tool", backref="versions")

class ToolPermission(Base):
    """
    Authorization rule for a tool action.
    """
    __tablename__ = "tool_permissions"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    tool_id = Column(String, ForeignKey("tools.id", ondelete="CASCADE"), nullable=False)
    permission_id = Column(String, ForeignKey("permissions.id", ondelete="CASCADE"), nullable=False)
    
    tool = relationship("Tool")
