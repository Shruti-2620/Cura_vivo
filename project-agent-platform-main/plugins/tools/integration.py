from plugins.tools.base import BaseTool
from typing import Any, Dict

class RequestIntegrationTool(BaseTool):
    @property
    def name(self) -> str:
        return "request_integration"
        
    @property
    def description(self) -> str:
        supported = ""
        try:
            if getattr(self, 'db', None):
                from plugins.agents.models import IntegrationProvider
                providers = self.db.query(IntegrationProvider).filter(IntegrationProvider.is_active == True).all()
                supported = ", ".join([p.provider_config_key for p in providers])
        except:
            pass
            
        supported_text = f" Currently Supported: {supported}" if supported else " (No integrations configured. DO NOT USE THIS TOOL)."
        return f"Output this immediately ONLY if the user is missing OAuth credentials for a supported provider.{supported_text} If the provider is NOT in the supported list (e.g. 'gmail' or custom APIs), DO NOT use this tool! Instead, instruct the user to provide a manual API key using the 'save_credential' tool."
        
    @property
    def parameters(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "provider": {"type": "string", "description": "The exact provider integration key (e.g. google)"}
            },
            "required": ["provider"]
        }
        
    def execute(self, provider: str = None, **kwargs) -> str:
        if not provider:
            return "[SYSTEM: INTEGRATION REQUEST ERROR]\nMissing provider."
            
        try:
            if getattr(self, 'db', None):
                from plugins.agents.models import IntegrationProvider
                providers = self.db.query(IntegrationProvider).filter(IntegrationProvider.is_active == True).all()
                supported = [p.provider_config_key for p in providers]
                if provider not in supported:
                    return f"[SYSTEM: INTEGRATION REJECTED]\nProvider '{provider}' is NOT supported for OAuth! You MUST use the `save_credential` tool to ask the user to input a manual API key."
        except Exception as e:
            pass
            
        return f"[SYSTEM: WAITING FOR INTEGRATION {provider}]"
