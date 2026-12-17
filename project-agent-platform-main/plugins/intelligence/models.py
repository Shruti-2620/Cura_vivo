from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Boolean, Text, JSON
from sqlalchemy.sql import func
from app.database.database import Base

class Signal(Base):
    __tablename__ = "signals"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    
    source = Column(String, nullable=False) # e.g. "gmail", "calendar"
    signal_type = Column(String, nullable=False) # e.g. "ALERT", "MEETING"
    title = Column(String, nullable=False)
    body = Column(Text, nullable=True)
    action_url = Column(String, nullable=True)
    metadata_data = Column(JSON, nullable=True) # raw data
    
    is_read = Column(Boolean, default=False)
    requires_approval = Column(Boolean, default=False)
    approval_payload = Column(JSON, nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
