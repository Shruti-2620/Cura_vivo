"""Which connected provider publishes a spec, and what it lets this user call.

This is the only place that reads the database. Everything vendor-specific
arrives as a row value: spec_type, spec_url, auth_style, runtime_hint,
preferred_apis. Seed JSON files only feed the migration — the agent never
reads them at runtime.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field

from plugins.capabilities.spec import Index, load_index

logger = logging.getLogger("capabilities.registry")

_ENGINE = None


def _get_engine():
    """Reuse the app engine. Never re-exec database.py (that print-spams every poll)."""
    global _ENGINE
    if _ENGINE is not None:
        return _ENGINE
    import sys

    mod = sys.modules.get("app.database.database")
    if mod is None:
        try:
            from app.database import database as mod
        except Exception:
            import importlib.util
            from pathlib import Path

            name = "_project_agent_db_engine"
            if name in sys.modules:
                mod = sys.modules[name]
            else:
                db_path = Path(__file__).resolve().parents[2] / "app" / "database" / "database.py"
                spec = importlib.util.spec_from_file_location(name, db_path)
                mod = importlib.util.module_from_spec(spec)
                sys.modules[name] = mod
                spec.loader.exec_module(mod)
    _ENGINE = mod.engine
    return _ENGINE


@dataclass
class ProviderSpec:
    provider: str
    name: str
    scopes: set = field(default_factory=set)
    spec_type: str = ""
    spec_url: str = ""
    auth_style: dict = field(default_factory=dict)
    runtime_hint: str = ""
    preferred_apis: tuple = ()

    @property
    def has_spec(self) -> bool:
        return bool(self.spec_type and (self.spec_url or self.spec_type == "discovery"))


def _apis_tuple(raw) -> tuple:
    if isinstance(raw, (list, tuple)):
        return tuple(str(a) for a in raw if a)
    return ()


def _provider_rows() -> dict:
    """Read integration_providers without using the request ORM session.

    The request/worker session is often mid-transaction. Querying it for
    providers raises ``concurrent operations are not permitted`` and left
    preferred_apis empty — which emptied the capability index.
    """
    try:
        import json

        from sqlalchemy import text

        engine = _get_engine()
    except Exception as e:
        logger.warning("Could not open engine for integration_providers: %s", e)
        return {}

    try:
        with engine.connect() as conn:
            result = conn.execute(
                text(
                    "SELECT provider_config_key, name, spec_type, spec_url, "
                    "auth_style, runtime_hint, preferred_apis, is_active "
                    "FROM integration_providers"
                )
            )
            rows = {}
            for row in result.fetchall():
                active = row[7]
                if active is False or active == 0:
                    continue
                key = str(row[0] or "")
                auth = row[4]
                preferred = row[6]
                if isinstance(auth, str):
                    try:
                        auth = json.loads(auth)
                    except Exception:
                        auth = {}
                if isinstance(preferred, str):
                    try:
                        preferred = json.loads(preferred)
                    except Exception:
                        preferred = []
                rows[key] = {
                    "spec_type": str(row[2] or ""),
                    "spec_url": str(row[3] or ""),
                    "auth_style": dict(auth or {}),
                    "runtime_hint": str(row[5] or ""),
                    "preferred_apis": _apis_tuple(preferred),
                    "name": str(row[1] or ""),
                }
            return rows
    except Exception as e:
        logger.warning("Could not read integration_providers: %s", e)
        return {}


def connected_specs(user_id, db=None) -> list[ProviderSpec]:
    """Connected providers, annotated with the spec their row points at."""
    if not user_id:
        return []
    try:
        from plugins.executions.workspace_scope import load_capabilities

        caps = load_capabilities(user_id, db)
    except Exception as e:
        logger.warning("Could not load connections: %s", e)
        return []

    rows = _provider_rows()

    out = []
    for conn in caps.connections:
        provider = str(conn.get("provider") or "")
        row = rows.get(provider) or {}
        name = str(conn.get("name") or row.get("name") or provider)
        out.append(
            ProviderSpec(
                provider=provider,
                name=name,
                scopes={str(s) for s in (conn.get("scopes") or []) if s},
                spec_type=str(row.get("spec_type") or ""),
                spec_url=str(row.get("spec_url") or ""),
                auth_style=dict(row.get("auth_style") or {}),
                runtime_hint=str(row.get("runtime_hint") or ""),
                preferred_apis=_apis_tuple(row.get("preferred_apis")),
            )
        )
    return out


def spec_providers(user_id, db=None) -> list[ProviderSpec]:
    return [s for s in connected_specs(user_id, db) if s.has_spec]


def index_for(spec: ProviderSpec) -> Index:
    return load_index(
        spec.provider,
        spec.scopes,
        spec_type=spec.spec_type,
        spec_url=spec.spec_url,
        preferred_apis=spec.preferred_apis,
    )


def resolve(provider: str | None, user_id, db=None) -> tuple:
    """(ProviderSpec, Index) for the named provider, or the only one that has a spec."""
    available = spec_providers(user_id, db)
    if not available:
        return None, None
    wanted = str(provider or "").strip().lower()
    if wanted:
        for spec in available:
            if spec.provider.lower() == wanted or wanted in spec.name.lower():
                return spec, index_for(spec)
        return None, None
    if len(available) == 1:
        return available[0], index_for(available[0])
    return None, None


def search_all(goal: str, user_id, db=None, provider: str | None = None, limit: int = 6) -> list:
    """[(ProviderSpec, Method)] ranked across every connected provider with a spec."""
    if provider:
        spec, index = resolve(provider, user_id, db)
        if not index:
            return []
        return [(spec, m) for m in index.search(goal, limit=limit)]

    hits = []
    for spec in spec_providers(user_id, db):
        try:
            index = index_for(spec)
        except Exception as e:
            logger.warning("Could not index %s: %s", spec.provider, e)
            continue
        hits.extend((spec, m) for m in index.search(goal, limit=limit))
    return hits[:limit]


def resolve_goal(
    goal: str,
    user_id,
    db=None,
    provider: str | None = None,
    margin: float = 3.0,
) -> tuple:
    """One-hop: (ProviderSpec, Method) when the goal has a clear winner, else (None, alts).

    ``margin`` is an absolute score gap (same as Index.pick_best).
    alts is [(ProviderSpec, Method), ...] for the caller to show when ambiguous.
    """
    goal = str(goal or "").strip()
    if not goal:
        return None, None, []

    if provider:
        spec, index = resolve(provider, user_id, db)
        if not index:
            return None, None, []
        winner, alts = index.pick_best(goal, margin=margin)
        paired = [(spec, m) for m in alts]
        if winner is None:
            return None, None, paired
        return spec, winner, paired

    available = spec_providers(user_id, db)
    if not available:
        return None, None, []

    scored = []
    for spec in available:
        try:
            index = index_for(spec)
        except Exception as e:
            logger.warning("Could not index %s: %s", spec.provider, e)
            continue
        for score, method in index.search_scored(goal, limit=4):
            scored.append((score, spec, method))
    if not scored:
        return None, None, []
    scored.sort(key=lambda item: (-item[0], item[2].id))
    alts = [(spec, method) for _, spec, method in scored[:6]]
    best_score, best_spec, best_method = scored[0]
    if len(scored) == 1 or (best_score - scored[1][0] >= margin and best_score >= 3.0):
        return best_spec, best_method, alts
    return None, None, alts
