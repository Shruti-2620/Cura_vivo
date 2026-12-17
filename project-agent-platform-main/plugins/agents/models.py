from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Boolean, Text, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database.database import Base

class AgentDefinition(Base):
    __tablename__ = "agent_definitions"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True) # True for migration safety
    
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    purpose = Column(Text, nullable=True)
    
    system_instructions = Column(Text, nullable=True)
    model_config = Column(JSON, default={})
    
    capabilities = Column(JSON, default=[])
    tools = Column(JSON, default=[])
    permissions = Column(JSON, default=[])
    
    memory_config = Column(JSON, default={})
    learning_config = Column(JSON, default={})
    execution_config = Column(JSON, default={})
    
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    organization = relationship("Organization")
    user = relationship("User")


class AgentToolPermission(Base):
    __tablename__ = "agent_tool_permissions"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    agent_id = Column(Integer, ForeignKey("agent_definitions.id", ondelete="CASCADE"), nullable=False)
    tool_id = Column(String, nullable=False)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class AgentKnowledgePermission(Base):
    __tablename__ = "agent_knowledge_permissions"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    agent_id = Column(Integer, ForeignKey("agent_definitions.id", ondelete="CASCADE"), nullable=False)
    knowledge_base_id = Column(Integer, ForeignKey("knowledge_bases.id", ondelete="CASCADE"), nullable=False)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class IntegrationProvider(Base):
    __tablename__ = "integration_providers"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    provider_config_key = Column(String, unique=True, index=True, nullable=False)
    name = Column(String, nullable=False)
    ui_type = Column(String, nullable=False)
    icon = Column(String, nullable=True)
    color = Column(String, nullable=True)
    description = Column(String, nullable=True)
    aliases = Column(JSON, default=[])

    # How to learn what this provider can do, so capabilities are data and not code.
    # spec_type: "discovery" | "openapi" | None. None means raw scripting only.
    spec_type = Column(String, nullable=True)
    spec_url = Column(String, nullable=True)
    auth_style = Column(JSON, nullable=True)
    runtime_hint = Column(String, nullable=True)
    # Discovery API names to scan first (e.g. drive, gmail, sheets). Lives in the DB.
    preferred_apis = Column(JSON, nullable=True)

    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
