import logging
import asyncio
from plugins.providers.registry import ProviderRegistry
from plugins.providers.google.lifecycle import GoogleProvider

logger = logging.getLogger("providers.init")


def init_plugin(app):
    logger.info("Initializing Providers Plugin...")

    # Register all specific provider overrides here
    ProviderRegistry.register(GoogleProvider())

    # Ensure Google watch table exists (and add columns on existing DBs)
    try:
        from app.database.database import Base, engine
        from plugins.providers.google import models as google_models  # noqa: F401
        from sqlalchemy import text, inspect

        Base.metadata.create_all(bind=engine, tables=[
            google_models.GoogleWatchChannel.__table__
        ])

        # Lightweight column backfill for existing deployments
        inspector = inspect(engine)
        if "google_watch_channels" in inspector.get_table_names():
            existing_cols = {c["name"] for c in inspector.get_columns("google_watch_channels")}
            with engine.begin() as conn:
                if "last_history_id" not in existing_cols:
                    conn.execute(text(
                        "ALTER TABLE google_watch_channels ADD COLUMN last_history_id VARCHAR"
                    ))
                # resource_id may have been NOT NULL without a default — leave as-is if present
        logger.info("GoogleWatchChannel table ready")
    except Exception as e:
        logger.error("Failed ensuring GoogleWatchChannel table: %s", e)

    # Renew Gmail watches before they expire
    try:
        from plugins.providers.google.renew import gmail_watch_renewal_loop
        asyncio.create_task(gmail_watch_renewal_loop())
        logger.info("Gmail watch renewal loop started")
    except Exception as e:
        logger.error("Failed starting Gmail watch renewal loop: %s", e)

    # Pre-warm Docker sandbox so first execute_python is not a 10–15s cold start
    try:
        import threading
        from plugins.tools.python import prewarm_sandbox

        threading.Thread(target=prewarm_sandbox, name="sandbox-prewarm", daemon=True).start()
        logger.info("Sandbox prewarm started in background")
    except Exception as e:
        logger.warning("Sandbox prewarm not started: %s", e)
