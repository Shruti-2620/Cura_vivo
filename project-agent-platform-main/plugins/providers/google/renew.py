"""Renew Gmail watches before they expire (~7 days)."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone, timedelta

import httpx

logger = logging.getLogger("providers.google.renew")


async def renew_expiring_gmail_watches():
    """Find active Gmail watches expiring within 24h (or already expired) and renew them."""
    from app.database.database import SessionLocal
    from plugins.providers.google.models import GoogleWatchChannel
    from plugins.agents.nango_client import NangoClient
    from plugins.providers.google.gmail_helpers import (
        register_gmail_watch,
        fetch_gmail_profile,
        upsert_watch_channel,
    )
    from app.database.models import User

    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc)
        threshold = now + timedelta(hours=24)

        channels = db.query(GoogleWatchChannel).filter(
            GoogleWatchChannel.service_name == "gmail",
            GoogleWatchChannel.is_active == True,  # noqa: E712
        ).all()

        nango = NangoClient()
        renewed = 0

        for channel in channels:
            expires = channel.expires_at
            if expires is not None and expires.tzinfo is None:
                expires = expires.replace(tzinfo=timezone.utc)

            # Renew if never set, expired, or expiring soon
            needs_renew = expires is None or expires <= threshold
            if not needs_renew:
                continue

            try:
                creds = nango.get_connection("google", str(channel.user_id), force_refresh=True)
                access_token = creds.get("access_token") if creds else None
                if not access_token:
                    logger.warning("Cannot renew Gmail watch for user %s: no token", channel.user_id)
                    continue

                async with httpx.AsyncClient() as client:
                    email = await fetch_gmail_profile(client, access_token)
                    watch = await register_gmail_watch(client, access_token)

                if not watch:
                    continue

                user = db.query(User).filter(User.id == channel.user_id).first()
                if user and email and not user.google_account_email:
                    user.google_account_email = email

                upsert_watch_channel(db, channel.user_id, watch, email_address=email)
                renewed += 1
                logger.info("Renewed Gmail watch for user %s", channel.user_id)
            except Exception as e:
                logger.exception("Failed renewing Gmail watch for user %s: %s", channel.user_id, e)

        if renewed:
            logger.info("Gmail watch renewal complete: %s renewed", renewed)
    except Exception as e:
        logger.exception("renew_expiring_gmail_watches failed: %s", e)
    finally:
        db.close()


async def gmail_watch_renewal_loop():
    """Background loop: renew watches every 6 hours."""
    # Small startup delay so DB/plugins finish booting
    await asyncio.sleep(30)
    while True:
        try:
            await renew_expiring_gmail_watches()
        except Exception as e:
            logger.exception("Watch renewal loop error: %s", e)
        await asyncio.sleep(6 * 3600)
