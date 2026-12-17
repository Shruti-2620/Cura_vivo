from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Text, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database.database import Base


class AgentMemory(Base):
    """
    Self-learning memory system for agents.
    Stores successful execution patterns that are automatically recalled
    when a similar task is encountered in the future.
    
    This table starts EMPTY — the system learns from its own successes.
    Over time, it builds a personalized knowledge base unique to each organization.
    """
    __tablename__ = "agent_skills"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    
    # What was the task?
    task_summary = Column(String, nullable=False)       # "Read unread Gmail emails"
    task_keywords = Column(String, nullable=False)      # "gmail,email,unread,read"
    
    # What worked?
    successful_code = Column(Text, nullable=False)      # The Python code that succeeded
    provider = Column(String, nullable=True)            # "google", "slack", etc.
    sdk_used = Column(String, nullable=True)            # "google-api-python-client"
    
    # Metadata
    success_count = Column(Integer, default=1)          # How many times this pattern was reused successfully
    last_used_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    organization = relationship("Organization")
