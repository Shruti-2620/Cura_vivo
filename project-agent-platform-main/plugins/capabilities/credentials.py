"""One credential path for every tool: the connection, never an API key request."""
from __future__ import annotations

import logging

logger = logging.getLogger("capabilities.credentials")

MISSING_INTEGRATION = "🚨 INTEGRATION MISSING 🚨"
MISSING_CREDENTIAL = "🚨 CREDENTIAL MISSING 🚨"


def configured_providers(db) -> list[str]:
    if not db:
        return []
    try:
        from plugins.agents.models import IntegrationProvider

        rows = (
            db.query(IntegrationProvider)
            .filter(IntegrationProvider.is_active == True)  # noqa: E712
            .all()
        )
        return [r.provider_config_key for r in rows if r.provider_config_key]
    except Exception as e:
        logger.warning("Could not read integration_providers: %s", e)
        return []


def saved_api_keys(db, user_id) -> dict:
    """Keys the owner stored themselves, for providers Nango does not carry."""
    if not (db and user_id):
        return {}
    try:
        from plugins.security.models import Credential

        rows = (
            db.query(Credential)
            .filter(Credential.user_id == user_id, Credential.type == "api_key")
            .all()
        )
        return {c.provider: c.secret_reference for c in rows if c.provider}
    except Exception as e:
        logger.warning("Could not read saved credentials: %s", e)
        return {}


def resolve_token(provider: str, user_id, db=None) -> str:
    """The provider's access token, or an exception saying which one is missing."""
    keys = saved_api_keys(db, user_id)
    try:
        from plugins.agents.nango_client import NangoClient

        nango = NangoClient()
        for force in (False, True):
            creds = nango.get_connection(provider, str(user_id), force_refresh=force)
            if creds and creds.get("access_token"):
                return creds["access_token"]
    except Exception as e:
        logger.info("Nango did not return a token for %s: %s", provider, e)

    if provider in keys:
        return keys[provider]

    if provider in configured_providers(db):
        raise Exception(
            f"{MISSING_INTEGRATION}: '{provider}' is configured but not connected for this user."
        )
    raise Exception(f"{MISSING_CREDENTIAL}: '{provider}'")


def auth_headers(provider: str, user_id, db=None, style: dict | None = None) -> dict:
    """Attach the token the way this provider's row says to."""
    token = resolve_token(provider, user_id, db)
    style = style or {}
    header = str(style.get("header") or "Authorization")
    prefix = style.get("prefix")
    if prefix is None:
        prefix = "Bearer" if str(style.get("scheme") or "bearer").lower() == "bearer" else ""
    value = f"{prefix} {token}".strip() if prefix else token
    return {header: value}
