from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Boolean, Text, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database.database import Base

class ToolRegistry(Base):
    __tablename__ = "tool_registry"
    
    id = Column(String, primary_key=True, index=True)
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    provider = Column(String, nullable=False)
    config = Column(JSON, default={})
    
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class ComposioConnection(Base):
    __tablename__ = "composio_connections"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    app_name = Column(String, nullable=False)
    composio_entity_id = Column(String, nullable=False)
    
class UserIntegration(Base):
    __tablename__ = "user_integrations"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    
    # N8N Credential Type (e.g., 'googleDocsOAuth2Api')
    integration_type = Column(String, nullable=False) 
    
    # User friendly name (e.g., 'My Personal Google Account')
    name = Column(String, nullable=False)
    
    # Secure JSON blob holding the OAuth tokens or API keys
    credentials_data = Column(JSON, nullable=False) 
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    organization = relationship("Organization")
    user = relationship("User")
