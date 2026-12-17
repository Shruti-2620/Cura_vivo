import logging
from typing import Optional
from fastapi import APIRouter

logger = logging.getLogger("providers.registry")

class ProviderOverride:
    """Base class for specific integration overrides (e.g. Google, Microsoft)."""
    
    @property
    def provider_names(self) -> list[str]:
        """Return a list of provider keys this handles (e.g., ['google', 'google-workspace'])."""
        return []
        
    async def on_connect(self, user_id: str, token_info: dict, db_session, org_id: str, agent_id: str):
        """
        Override the default generic connection setup. 
        Use this to register specific webhooks (like Gmail watch) and spawn custom Architect workflows.
        """
        pass
        
    def get_webhook_router(self) -> Optional[APIRouter]:
        """Return a specific FastAPI router for this provider's webhooks."""
        return None

class ProviderRegistry:
    _providers: dict[str, ProviderOverride] = {}
    
    @classmethod
    def register(cls, provider: ProviderOverride):
        for name in provider.provider_names:
            cls._providers[name] = provider
            logger.info(f"📦 Registered Provider Override for: {name}")
            
    @classmethod
    def get(cls, provider_name: str) -> Optional[ProviderOverride]:
        return cls._providers.get(provider_name.lower())
        
    @classmethod
    def get_all_routers(cls) -> list[APIRouter]:
        routers = []
        for provider in set(cls._providers.values()):
            router = provider.get_webhook_router()
            if router:
                routers.append(router)
        return routers
