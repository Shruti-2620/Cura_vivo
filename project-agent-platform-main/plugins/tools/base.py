from abc import ABC, abstractmethod
from typing import Any, Dict

class BaseTool(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        pass
        
    @property
    @abstractmethod
    def description(self) -> str:
        pass
        
    @property
    @abstractmethod
    def parameters(self) -> Dict[str, Any]:
        pass

    @property
    def effect(self) -> str:
        """read = safe to overlap; write = wait until the message ends; finish = close the task."""
        return "write"

    @property
    def needs_approval(self) -> bool:
        """External mutation. The viewer document and memory writes stay false."""
        return False

    @property
    def required_scopes(self) -> set:
        """Empty means the tool is internal and always available."""
        return set()

    @abstractmethod
    def execute(self, **kwargs) -> Any:
        pass
        
    def get_openai_schema(self) -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters
            }
        }
