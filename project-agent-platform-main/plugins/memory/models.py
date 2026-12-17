from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Text, JSON
from sqlalchemy.sql import func
from app.database.database import Base

class AgentMemory(Base):
    """Stores vector-based long term memory for the agent"""
    __tablename__ = "agent_memories"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    
    # Raw memory content (e.g. "User prefers FastAPI over Flask")
    content = Column(Text, nullable=False)
    
    # Context or category of the memory (optional, e.g. "code_style", "api_docs")
    category = Column(String, nullable=True)
    
    # The 1536-dimensional vector for OpenAI text-embedding-3-small
    embedding = Column(JSON, nullable=False)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
