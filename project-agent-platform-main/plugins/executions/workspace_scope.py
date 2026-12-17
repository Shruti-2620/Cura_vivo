"""What this user can actually do, loaded from Nango + the integrations table.

Capability labels come from:
- connected provider keys, names, and aliases (integration_providers)
- oauth_scopes configured on the Nango integration
- scopes granted on the user's connection

No product list is hardcoded. If the ask names a host or platform that is not
in that set, it is skipped.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

logger = logging.getLogger("executions.workspace_scope")

_SCOPE_STOP = {
    "https", "http", "www", "com", "org", "net", "auth", "oauth", "oauth2",
    "userinfo", "openid", "accounts", "api", "apis", "v1", "v2", "scope",
}


@dataclass
class WorkspaceCapabilities:
    labels: set[str] = field(default_factory=set)
    displays: list[str] = field(default_factory=list)
    connections: list[dict] = field(default_factory=list)

    def summary(self) -> str:
        if not self.displays:
            return "nothing connected"
        return "; ".join(self.displays)

    def skip_message(self) -> str:
        return (
            f"Skipped — that needs a platform or scope that is not connected. "
            f"Connected now: {self.summary()}."
        )


def _tokens(value: str) -> set[str]:
    out = set()
    raw = (value or "").strip().lower()
    if not raw:
        return out
    tail = raw.rstrip("/").split("/")[-1]
    pieces = re.split(r"[./_\-\s:+]+", tail if "://" in raw or "/" in raw else raw)
    for piece in pieces:
        if len(piece) >= 4 and piece not in _SCOPE_STOP and not piece.isdigit():
            out.add(piece)
            if piece.endswith("s") and len(piece) > 5:
                out.add(piece[:-1])
    return out


def _scope_values(raw) -> list[str]:
    if not raw:
        return []
    if isinstance(raw, list):
        return [str(s) for s in raw if s]
    if isinstance(raw, str):
        return [p for p in re.split(r"[\s,]+", raw) if p]
    return []


def _granted_scopes(conn: dict) -> list[str]:
    creds = conn.get("credentials") or {}
    return _scope_values(creds.get("scope") or creds.get("scopes"))


def load_capabilities(user_id: int | None, db=None) -> WorkspaceCapabilities:
    caps = WorkspaceCapabilities()
    if not user_id:
        return caps

    try:
        from plugins.agents.nango_client import NangoClient
        nango = NangoClient()
        configs = {
            (c.get("unique_key") or c.get("provider")): c
            for c in (nango.get_configs() or [])
            if c.get("unique_key") or c.get("provider")
        }
        connections = nango.list_connections(str(user_id)) or []
    except Exception as e:
        logger.warning("Could not load Nango capabilities for user %s: %s", user_id, e)
        return caps

    db_rows = {}
    try:
        import json

        from sqlalchemy import text

        from plugins.capabilities.registry import _get_engine

        with _get_engine().connect() as conn:
            result = conn.execute(
                text(
                    "SELECT provider_config_key, name, aliases, is_active "
                    "FROM integration_providers"
                )
            )
            for row in result.fetchall():
                if row[3] is False or row[3] == 0:
                    continue
                key = str(row[0] or "")
                aliases = row[2]
                if isinstance(aliases, str):
                    try:
                        aliases = json.loads(aliases)
                    except Exception:
                        aliases = []

                class _Row:
                    pass

                item = _Row()
                item.provider_config_key = key
                item.name = row[1]
                item.aliases = aliases or []
                db_rows[key] = item
    except Exception as e:
        logger.warning("Could not load integration_providers: %s", e)

    seen = set()
    for conn in connections:
        key = str(conn.get("provider_config_key") or conn.get("provider") or "").strip()
        if not key or key in seen:
            continue
        seen.add(key)

        row = db_rows.get(key)
        name = (row.name if row and row.name else key.replace("-", " ").replace("_", " ").title())
        aliases = list(row.aliases or []) if row else []

        config = configs.get(key) or {}
        configured = _scope_values(config.get("oauth_scopes") or config.get("scopes"))
        granted = _granted_scopes(conn)
        # Prefer API scopes the user granted. Identity-only payloads (openid/email)
        # are not useful for capability filtering — fall back to Nango Connect config.
        def _api_only(values: list[str]) -> list[str]:
            skip = {"openid", "email", "profile", "userinfo", "userinfo.email", "userinfo.profile"}
            out = []
            for scope in values:
                tail = str(scope).rstrip("/").split("/")[-1].lower()
                if tail in skip or tail.startswith("userinfo"):
                    continue
                out.append(scope)
            return out

        scopes = _api_only(granted) or _api_only(configured) or granted or configured

        labels = set(_tokens(key))
        labels |= _tokens(name)
        for alias in aliases:
            labels |= _tokens(str(alias))
        for scope in scopes:
            labels |= _tokens(scope)
        caps.labels |= labels

        scope_bits = sorted({t for s in scopes for t in _tokens(s)})
        display = name if not scope_bits else f"{name} ({', '.join(scope_bits[:8])})"
        caps.displays.append(display)
        caps.connections.append({
            "id": conn.get("connection_id"),
            "provider": key,
            "name": name,
            "scopes": scopes,
        })

    return caps


def _mentions_capability(blob: str, labels: set[str]) -> bool:
    words = set(re.findall(r"[a-z0-9]{4,}", blob.lower()))
    for label in labels:
        if label in words or label in blob:
            return True
        for word in words:
            if len(word) < 4:
                continue
            if word in label or label in word or label.endswith(word) or word.endswith(label):
                return True
    return False


def _unconnected_hosts(text: str, labels: set[str]) -> list[str]:
    """Hosts named in the text that do not match any connected provider/scope."""
    found = []
    for host in re.findall(r"(?<!@)\b(?:[a-z0-9-]+\.)+[a-z]{2,}\b", text, re.I):
        host = host.lower().rstrip(".")
        parts = [p for p in host.split(".") if p and p not in _SCOPE_STOP]
        if any(part in labels or any(part in label or label in part for label in labels) for part in parts if len(part) >= 4):
            continue
        found.append(host)
    return found


def out_of_workspace_reason(text: str, user_id: int | None = None, db=None) -> str | None:
    """Skip only when the ask names a platform that is not among connected Nango scopes."""
    blob = (text or "").strip()
    if not blob or not user_id:
        return None

    caps = load_capabilities(user_id, db)
    if not caps.labels:
        # Nothing connected — only skip when the text names an external host.
        hosts = _unconnected_hosts(blob, set())
        if hosts:
            return (
                "Skipped — no integrations are connected, and this asks for "
                f"{', '.join(hosts[:3])}."
            )
        return None

    if _mentions_capability(blob, caps.labels):
        return None

    hosts = _unconnected_hosts(blob, caps.labels)
    if hosts:
        return caps.skip_message()
    return None
