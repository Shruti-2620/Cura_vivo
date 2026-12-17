import logging
import asyncio
import httpx
from plugins.providers.registry import ProviderOverride

logger = logging.getLogger("providers.google")


class GoogleProvider(ProviderOverride):
    @property
    def provider_names(self) -> list[str]:
        return ["google", "google-workspace", "gmail"]

    async def on_connect(self, user_id: str, token_info: dict, db_session, org_id: str, agent_id: str):
        """
        Register / renew Gmail push watch and bind the user's Gmail address
        so Pub/Sub notifications can be routed correctly.
        """
        access_token = (
            token_info.get("credentials", {}).get("access_token")
            or token_info.get("access_token")
        )
        if not access_token:
            logger.error("Google on_connect: missing access_token for user %s", user_id)
            return

        logger.info("Setting up Google automation for user %s", user_id)

        try:
            from app.database.database import SessionLocal
            from app.database.models import User
            from plugins.providers.google.gmail_helpers import (
                fetch_gmail_profile,
                register_gmail_watch,
                upsert_watch_channel,
            )

            async with httpx.AsyncClient() as client:
                email_address = await fetch_gmail_profile(client, access_token)
                watch = await register_gmail_watch(client, access_token)

            db = SessionLocal()
            try:
                uid = int(user_id)
                user = db.query(User).filter(User.id == uid).first()
                if user and email_address:
                    # Bind Gmail identity used by Pub/Sub routing
                    conflict = db.query(User).filter(
                        User.google_account_email == email_address,
                        User.id != uid,
                    ).first()
                    if conflict:
                        logger.warning(
                            "Gmail %s already bound to user %s; skipping rebind for user %s",
                            email_address, conflict.id, uid,
                        )
                    else:
                        user.google_account_email = email_address
                        db.commit()
                        logger.info("Bound google_account_email=%s for user %s", email_address, uid)

                if watch:
                    upsert_watch_channel(db, uid, watch, email_address=email_address)
                    logger.info(
                        "Gmail watch active for user %s (historyId=%s, expires=%s)",
                        uid,
                        watch.get("historyId"),
                        watch.get("expiration"),
                    )
                else:
                    logger.error("Gmail watch registration failed for user %s", user_id)
            finally:
                db.close()
        except Exception as e:
            logger.exception("Error in Google on_connect for user %s: %s", user_id, e)

    def get_webhook_router(self):
        from plugins.providers.google.webhooks import google_webhook_router
        return google_webhook_router
