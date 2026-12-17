import asyncio
import logging
from app.database.database import SessionLocal
from plugins.agents.models import IntegrationProvider
from plugins.agents.nango_client import NangoClient

logger = logging.getLogger("app")

async def sync_nango_providers():
    """Background worker to periodically sync Nango providers to the DB."""
    # Run immediately on startup, then every hour
    while True:
        try:
            logger.info("🔄 Syncing Nango integration providers to database...")
            nango = NangoClient()
            providers = nango.get_configured_providers()
            
            if providers:
                db = SessionLocal()
                try:
                    added_count = 0
                    for provider_key in providers:
                        existing = db.query(IntegrationProvider).filter(IntegrationProvider.provider_config_key == provider_key).first()
                        
                        metadata = {
                            "name": provider_key.capitalize() + " Account",
                            "ui_type": provider_key,
                            "icon": "🔗",
                            "color": "from-gray-500 to-gray-600",
                            "desc": f"Connect your {provider_key.capitalize()} account.",
                            "aliases": [provider_key.lower()]
                        }
                        
                        if not existing:
                            new_provider = IntegrationProvider(
                                provider_config_key=provider_key,
                                name=metadata["name"],
                                ui_type=metadata["ui_type"],
                                icon=metadata["icon"],
                                color=metadata["color"],
                                description=metadata.get("desc", ""),
                                aliases=metadata.get("aliases", [])
                            )
                            db.add(new_provider)
                            added_count += 1
                        else:
                            new_aliases = metadata.get("aliases", [])
                            if existing.aliases != new_aliases:
                                existing.aliases = new_aliases
                            
                    # Remove providers from DB that are no longer in Nango
                    removed_count = db.query(IntegrationProvider).filter(IntegrationProvider.provider_config_key.notin_(providers)).delete(synchronize_session=False)
                    
                    db.commit()
                    logger.info(f"✅ Successfully synced {len(providers)} integration providers ({added_count} new, {removed_count} removed).")
                finally:
                    db.close()
            else:
                logger.warning("⚠️ No Nango providers found to sync.")
                
        except Exception as e:
            logger.error(f"❌ Error syncing Nango providers: {e}")
            
        # Sleep for 1 hour (3600 seconds) before next sync
        await asyncio.sleep(3600)
