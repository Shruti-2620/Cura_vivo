from sqlalchemy.orm import Session
from datetime import datetime
from plugins.executions.models import ExecutionTrace
import time

class AgentTracer:
    """
    State-of-the-art Observability Engine for Agentic AI.
    Records LLM inferences, tool executions, and latency metrics.
    """
    def __init__(self, db: Session, execution_id: int):
        self.db = db
        self.execution_id = execution_id
        
    def start_trace(self, operation_type: str, operation_name: str, input_data: dict = None) -> int:
        """Starts a trace and returns the trace ID."""
        if not self.db:
            return None
            
        if input_data is None:
            input_data = {}
            
        trace = ExecutionTrace(
            execution_id=self.execution_id,
            operation_type=operation_type,
            operation_name=operation_name,
            input_data=input_data,
            started_at=datetime.utcnow()
        )
        self.db.add(trace)
        self.db.commit()
        return trace.id
        
    def end_trace(self, trace_id: int, output_data: dict = None, metrics: dict = None, status: str = "SUCCESS", error_message: str = None):
        """Ends a trace and records metrics."""
        if not self.db or not trace_id:
            return
            
        trace = self.db.query(ExecutionTrace).filter(ExecutionTrace.id == trace_id).first()
        if not trace:
            return
            
        now = datetime.utcnow()
        trace.completed_at = now
        trace.duration_ms = int((now.replace(tzinfo=None) - trace.started_at.replace(tzinfo=None)).total_seconds() * 1000)
        
        if output_data:
            trace.output_data = output_data
            
        if metrics:
            trace.prompt_tokens = metrics.get("prompt_tokens", 0)
            trace.completion_tokens = metrics.get("completion_tokens", 0)
            trace.total_tokens = metrics.get("total_tokens", 0)
            
        trace.status = status
        if error_message:
            trace.error_message = str(error_message)
            
        self.db.commit()
