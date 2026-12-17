from sqlalchemy import Column, Integer, String, DateTime
from sqlalchemy.sql import func
from app.database.database import Base

class IntegrationDiscovery(Base):
    __tablename__ = "integration_discoveries"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(Integer, index=True, nullable=False)
    provider_name = Column(String, index=True, nullable=False)
    custom_instructions = Column(String, nullable=True) # Directives/constraints for the AI
    discovered_at = Column(DateTime(timezone=True), server_default=func.now())
