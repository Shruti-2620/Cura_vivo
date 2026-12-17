"""Teach integration_providers where each vendor publishes its own capability spec.

Run once after deploying the capability tools:

    python migrate_capabilities.py

Loads the engine by file path so this does not import the FastAPI app (or redis).
Vendor-specific rows come from plugins/capabilities/seeds/*.json — written into
the database. At runtime the agent only reads integration_providers.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from sqlalchemy import inspect, text

_BACKEND = Path(__file__).resolve().parent
_DB_PATH = _BACKEND / "app" / "database" / "database.py"
_SEEDS_DIR = _BACKEND / "plugins" / "capabilities" / "seeds"


def _load_engine():
    spec = importlib.util.spec_from_file_location("agent_db_engine", _DB_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.engine


engine = _load_engine()

TABLE = "integration_providers"

NEW_COLUMNS = {
    "spec_type": "VARCHAR",
    "spec_url": "VARCHAR",
    "auth_style": "JSON",
    "runtime_hint": "VARCHAR",
    "preferred_apis": "JSON",
}


def _json_type(dialect: str) -> str:
    return "JSONB" if dialect == "postgresql" else "JSON"


def load_seeds() -> list[dict]:
    """Every *.json under capabilities/seeds. Missing folder means no vendors configured."""
    if not _SEEDS_DIR.is_dir():
        return []
    out = []
    for path in sorted(_SEEDS_DIR.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"skip {path.name}: {e}")
            continue
        if not isinstance(data, dict):
            continue
        match = data.get("match") or [path.stem]
        if isinstance(match, str):
            match = [match]
        data["match"] = [str(m).lower() for m in match if m]
        data["_file"] = path.name
        out.append(data)
    return out


def add_columns() -> None:
    inspector = inspect(engine)
    if TABLE not in inspector.get_table_names():
        print(f"{TABLE} does not exist yet — start the app once, then re-run this.")
        return

    existing = {c["name"] for c in inspector.get_columns(TABLE)}
    dialect = engine.dialect.name
    with engine.begin() as conn:
        for column, kind in NEW_COLUMNS.items():
            if column in existing:
                print(f"{column} already present")
                continue
            sql_type = _json_type(dialect) if kind == "JSON" else kind
            conn.execute(text(f"ALTER TABLE {TABLE} ADD COLUMN {column} {sql_type}"))
            print(f"added {column}")


def seed_rows() -> None:
    inspector = inspect(engine)
    if TABLE not in inspector.get_table_names():
        return
    seeds = load_seeds()
    if not seeds:
        print(f"no seed files in {_SEEDS_DIR}")
        return

    dialect = engine.dialect.name
    auth_cast = "CAST(:auth_style AS jsonb)" if dialect == "postgresql" else ":auth_style"
    apis_cast = "CAST(:preferred_apis AS jsonb)" if dialect == "postgresql" else ":preferred_apis"
    touched = 0
    with engine.begin() as conn:
        rows = conn.execute(
            text(
                f"SELECT id, provider_config_key, name, spec_type, spec_url FROM {TABLE}"
            )
        ).fetchall()
        for row in rows:
            key = str(row[1] or "")
            name = str(row[2] or "")
            blob = f"{key} {name}".lower()
            for values in seeds:
                if not any(marker in blob for marker in values.get("match") or []):
                    continue
                # Always refresh from the seed file so the DB stays the runtime source of truth.
                conn.execute(
                    text(
                        f"UPDATE {TABLE} SET spec_type = :spec_type, spec_url = :spec_url, "
                        f"auth_style = {auth_cast}, runtime_hint = :runtime_hint, "
                        f"preferred_apis = {apis_cast} "
                        f"WHERE id = :id"
                    ),
                    {
                        "id": row[0],
                        "spec_type": values["spec_type"],
                        "spec_url": values["spec_url"],
                        "auth_style": json.dumps(values.get("auth_style") or {"scheme": "bearer"}),
                        "runtime_hint": values.get("runtime_hint") or "",
                        "preferred_apis": json.dumps(values.get("preferred_apis") or []),
                    },
                )
                touched += 1
                print(f"{key}: seeded from {values.get('_file')} ({values['spec_type']})")
                break
    if not touched:
        print("no rows matched a seed — capability tools stay off until a spec is set")


if __name__ == "__main__":
    add_columns()
    seed_rows()
    print("Capability migration completed.")
