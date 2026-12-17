from plugins.webhooks.routes import router, attach_provider_routers
import logging

logger = logging.getLogger("webhooks")


def init_plugin(app):
    # Providers must register overrides first (PluginLoader is alphabetical:
    # "providers" before "webhooks"). Attach their routers here — not at import
    # time — so /api/v1/webhooks/google is always present.
    n = attach_provider_routers()
    if n == 0:
        logger.warning(
            "No provider webhook routers attached — Gmail Pub/Sub will 404 on /api/v1/webhooks/google"
        )
    else:
        logger.info("Attached %s provider webhook router(s)", n)
    app.include_router(router, prefix="/api/v1")
