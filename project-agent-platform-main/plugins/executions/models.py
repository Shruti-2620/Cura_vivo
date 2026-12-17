import os
from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Boolean, Text, JSON
from sqlalchemy.orm import relationship, backref
from sqlalchemy.sql import func
from app.database.database import Base

class Execution(Base):
    __tablename__ = "executions"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    todo_id = Column(Integer, ForeignKey("todos.id", ondelete="CASCADE"), nullable=False)
    agent_id = Column(Integer, ForeignKey("agent_definitions.id", ondelete="CASCADE"), nullable=False)
    parent_execution_id = Column(Integer, ForeignKey("executions.id", ondelete="CASCADE"), nullable=True)
    
    status = Column(String, default="PENDING")
    agent_state = Column(JSON, default={})
    retry_count = Column(Integer, default=0)
    max_retries = Column(Integer, default=3)
    error_message = Column(Text, nullable=True)
    output = Column(JSON, nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    todo = relationship("TODO")
    agent = relationship("AgentDefinition")
    sub_executions = relationship(
        "Execution",
        backref=backref("parent_execution", remote_side=[id]),
        foreign_keys=[parent_execution_id],
    )
    steps = relationship("ExecutionStep", back_populates="execution", cascade="all, delete-orphan")
    checkpoints = relationship("ExecutionCheckpoint", back_populates="execution", cascade="all, delete-orphan")
    traces = relationship("ExecutionTrace", back_populates="execution", cascade="all, delete-orphan")

class ExecutionStep(Base):
    __tablename__ = "execution_steps"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    execution_id = Column(Integer, ForeignKey("executions.id", ondelete="CASCADE"), nullable=False)
    step_type = Column(String, nullable=False)
    name = Column(String, nullable=True)
    
    input_data = Column(JSON, default={})
    output_data = Column(JSON, default={})
    status = Column(String, default="PENDING")
    
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    execution = relationship("Execution", back_populates="steps")

class ExecutionCheckpoint(Base):
    __tablename__ = "execution_checkpoints"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    execution_id = Column(Integer, ForeignKey("executions.id", ondelete="CASCADE"), nullable=False)
    step_id = Column(Integer, ForeignKey("execution_steps.id", ondelete="SET NULL"), nullable=True)
    
    state_data = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    execution = relationship("Execution", back_populates="checkpoints")
    step = relationship("ExecutionStep")

class ExecutionTrace(Base):
    __tablename__ = "execution_traces"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    execution_id = Column(Integer, ForeignKey("executions.id", ondelete="CASCADE"), nullable=False)
    
    # Trace details
    operation_type = Column(String, nullable=False) # e.g. 'llm_call', 'tool_execution'
    operation_name = Column(String, nullable=True) # e.g. os.getenv("OPENAI_MODEL_NAME", os.getenv("OPENAI_MODEL_NAME", "gpt-4o")), 'search_web'
    
    # Timing
    started_at = Column(DateTime(timezone=True), server_default=func.now())
    completed_at = Column(DateTime(timezone=True), nullable=True)
    duration_ms = Column(Integer, nullable=True)
    
    # Data
    input_data = Column(JSON, default={})
    output_data = Column(JSON, default={})
    
    # Metrics
    prompt_tokens = Column(Integer, default=0)
    completion_tokens = Column(Integer, default=0)
    total_tokens = Column(Integer, default=0)
    
    # Error Tracking
    status = Column(String, default="SUCCESS") # SUCCESS, ERROR
    error_message = Column(Text, nullable=True)
    
    execution = relationship("Execution", back_populates="traces")
