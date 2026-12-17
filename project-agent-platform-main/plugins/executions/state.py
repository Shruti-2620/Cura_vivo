from pydantic import BaseModel, Field
from typing import Dict, Any, List, Optional
from datetime import datetime

class AgentIdentity(BaseModel):
    agent_id: str
    agent_type: str = "hermes"
    agent_version: str = "1.0.0"
    execution_id: str

class AgentContext(BaseModel):
    organization_context: Dict[str, Any] = Field(default_factory=dict)
    user_context: Dict[str, Any] = Field(default_factory=dict)
    workflow_context: Dict[str, Any] = Field(default_factory=dict)
    execution_context: Dict[str, Any] = Field(default_factory=dict)

class ExecutionInfo(BaseModel):
    status: str = "CREATED"
    current_step: Optional[str] = None
    previous_step: Optional[str] = None
    attempt: int = 1

class AgentIO(BaseModel):
    input_data: Dict[str, Any] = Field(default_factory=dict)
    intermediate_results: Dict[str, Any] = Field(default_factory=dict)
    final_output: Optional[Dict[str, Any]] = None
    artifacts: List[str] = Field(default_factory=list)

class ToolInteraction(BaseModel):
    tool_calls: List[Dict[str, Any]] = Field(default_factory=list)
    tool_results: Dict[str, Any] = Field(default_factory=dict)
    tool_status: Dict[str, str] = Field(default_factory=dict)
    tool_errors: List[Dict[str, Any]] = Field(default_factory=list)

class ErrorInfo(BaseModel):
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    error_source: Optional[str] = None
    retry_information: Dict[str, Any] = Field(default_factory=dict)

class AgentState(BaseModel):
    """
    H-030 AgentState: Represents the complete logical state of an agent execution.
    """
    identity: AgentIdentity
    context: AgentContext = Field(default_factory=AgentContext)
    execution: ExecutionInfo = Field(default_factory=ExecutionInfo)
    io: AgentIO = Field(default_factory=AgentIO)
    tools: ToolInteraction = Field(default_factory=ToolInteraction)
    messages: List[Dict[str, Any]] = Field(default_factory=list)
    errors: ErrorInfo = Field(default_factory=ErrorInfo)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    
    def to_dict(self):
        return self.model_dump()
