from abc import ABC, abstractmethod
from typing import Any, Dict

class QueueInterface(ABC):
    """
    H-051: Queue/Event Infrastructure Interface.
    Decouples the platform from specific message brokers (RabbitMQ, Redis, Kafka, etc.)
    """
    
    @abstractmethod
    def publish(self, topic: str, payload: Dict[str, Any], **kwargs):
        """Publish a message to the queue."""
        pass
        
    @abstractmethod
    def consume(self, topic: str, callback):
        """Consume messages from the queue."""
        pass
        
    @abstractmethod
    def acknowledge(self, message_id: str):
        """Acknowledge successful processing."""
        pass
        
    @abstractmethod
    def retry(self, message_id: str, delay_ms: int):
        """Send message back to queue for retry."""
        pass
