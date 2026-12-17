"""Recipes that already worked, recalled the next time a similar task shows up.

The table is agent_skills. It starts empty. A gated success writes the method
sequence (or the script, when there was no spec) and a later run sees a short
block of what to call, not the old ids.
"""
from __future__ import annotations

import json
import logging
import os
import re
from datetime import datetime, timezone

logger = logging.getLogger("skills.service")

_STOP = {
    "the", "a", "an", "and", "or", "to", "of", "for", "in", "on", "with",
    "this", "that", "it", "please", "write", "document", "send",
}


def skills_enabled() -> bool:
    return os.getenv("AGENT_SKILLS_ENABLED", "true").strip().lower() in (
        "1", "true", "yes", "on",
    )


def _tokens(text: str) -> set[str]:
    return {
        t for t in re.findall(r"[a-z0-9]{3,}", (text or "").lower())
        if t not in _STOP
    }


def keywords_for(text: str) -> str:
    return ",".join(sorted(_tokens(text))[:24])


def _summarize_recipe(code: str) -> str:
    """A one-line description of a saved method sequence, or a short script hint."""
    raw = (code or "").strip()
    if raw.startswith("[") or raw.startswith("{"):
        try:
            payload = json.loads(raw)
        except Exception:
            payload = None
        steps = payload if isinstance(payload, list) else [payload] if isinstance(payload, dict) else []
        names = []
        for step in steps[:6]:
            if not isinstance(step, dict):
                continue
            method = str(step.get("method") or "")
            extra = []
            if step.get("had_media"):
                extra.append("media")
            if extra:
                method = f"{method} ({', '.join(extra)})"
            if method:
                names.append(method)
        if names:
            return " → ".join(names)
    first = next((ln.strip() for ln in raw.splitlines() if ln.strip()), "")
    return first[:160]


def save_skill(
    db,
    *,
    organization_id: int,
    task_summary: str,
    successful_code: str,
    provider: str | None = None,
    sdk_used: str | None = None,
):
    """Remember what worked. Same keywords + provider + recipe bumps the count."""
    if not skills_enabled() or not db or not organization_id:
        return None
    summary = (task_summary or "").strip()[:240]
    code = (successful_code or "").strip()
    if not summary or not code:
        return None
    try:
        from plugins.skills.models import AgentMemory

        keys = keywords_for(summary)
        existing = (
            db.query(AgentMemory)
            .filter(
                AgentMemory.organization_id == organization_id,
                AgentMemory.provider == (provider or None),
                AgentMemory.task_keywords == keys,
                AgentMemory.successful_code == code[:8000],
            )
            .first()
        )
        now = datetime.now(timezone.utc)
        if existing:
            existing.success_count = int(existing.success_count or 1) + 1
            existing.last_used_at = now
            db.add(existing)
            db.commit()
            return existing
        row = AgentMemory(
            organization_id=organization_id,
            task_summary=summary,
            task_keywords=keys,
            successful_code=code[:8000],
            provider=provider,
            sdk_used=sdk_used,
            success_count=1,
            last_used_at=now,
        )
        db.add(row)
        db.commit()
        return row
    except Exception as e:
        logger.warning("Could not save a skill: %s", e)
        try:
            db.rollback()
        except Exception:
            pass
        return None


def recall_skills(
    db,
    *,
    organization_id: int,
    query: str,
    limit: int = 3,
) -> list:
    if not skills_enabled() or not db or not organization_id:
        return []
    wanted = _tokens(query)
    if len(wanted) < 2:
        return []
    try:
        from plugins.skills.models import AgentMemory

        rows = (
            db.query(AgentMemory)
            .filter(AgentMemory.organization_id == organization_id)
            .order_by(AgentMemory.success_count.desc(), AgentMemory.id.desc())
            .limit(40)
            .all()
        )
    except Exception as e:
        logger.warning("Could not recall skills: %s", e)
        return []

    scored = []
    for row in rows:
        have = set((row.task_keywords or "").split(",")) | _tokens(row.task_summary or "")
        score = len(wanted & have)
        if score >= 2:
            scored.append((score, int(row.success_count or 0), row))
    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [row for _, _, row in scored[:limit]]


def mark_reused(db, rows: list) -> None:
    if not db or not rows:
        return
    try:
        now = datetime.now(timezone.utc)
        for row in rows:
            row.last_used_at = now
            row.success_count = int(row.success_count or 1) + 1
            db.add(row)
        db.commit()
    except Exception as e:
        logger.warning("Could not bump skill use counts: %s", e)
        try:
            db.rollback()
        except Exception:
            pass


def format_skills_block(rows: list) -> str:
    if not rows:
        return ""
    lines = [
        "Recipes that worked before (reuse the method sequence, never the old ids):"
    ]
    for row in rows:
        recipe = _summarize_recipe(row.successful_code or "")
        provider = f" via {row.provider}" if row.provider else ""
        lines.append(f"- {row.task_summary}{provider}: {recipe}")
    return "\n".join(lines)
