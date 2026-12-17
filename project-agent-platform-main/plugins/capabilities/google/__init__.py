"""Google Workspace capability adapter.

Google quirks (Gmail raw, Drive Doc upload, share, sheets, calendar, tasks due, …)
belong in this adapter so call_capability sends valid arguments. execute_python is
for steps with no published capability — not a workaround for bad params/body.

Agent-facing Google instructions live in prompt.runtime_rules() — not in the
generic prompt_builder. LINK CLAUSE: Docs/Sheets/Slides → docs.google.com edit
URLs; Drive file/d/…/view only for binaries.
"""
from __future__ import annotations

from plugins.capabilities.google.adapt import prepare_call
from plugins.capabilities.google.blocked import blocked_reason, hint_for as google_hint_for
from plugins.capabilities.google.discovery import (
    DEFAULT_PREFERRED,
    DISCOVERY_REST,
    SEARCH_ALIASES,
    expand_goal_tokens,
)
from plugins.capabilities.google.prompt import runtime_rules
from plugins.capabilities.google.ranking import adjust_score
from plugins.capabilities.google.recipes import prepare_from_task, remember_payload
from plugins.capabilities.google.surface import format_success

PROVIDER_MARKERS = ("google",)


def matches(provider: str, name: str = "") -> bool:
    blob = f"{provider or ''} {name or ''}".lower()
    return any(marker in blob for marker in PROVIDER_MARKERS)


def has_adapter(provider: str, name: str = "") -> bool:
    return matches(provider, name)


__all__ = [
    "DEFAULT_PREFERRED",
    "DISCOVERY_REST",
    "SEARCH_ALIASES",
    "adjust_score",
    "blocked_reason",
    "expand_goal_tokens",
    "format_success",
    "google_hint_for",
    "has_adapter",
    "matches",
    "prepare_call",
    "prepare_from_task",
    "remember_payload",
    "runtime_rules",
]
