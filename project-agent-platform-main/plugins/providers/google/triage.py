"""
Gmail pre-spawn triage (always cheapest mini model).

Goal: only wake the full agent when the email can be handled with the user's
connected workspace integrations (reply, calendar/meeting, docs/sheets, tasks).
Ignore promotional/marketing, server alerts, infra noise, and anything that
cannot land in those tools.

Modes (GMAIL_TRIAGE_MODE):
- mini   — always ask OPENAI_TRIAGE_MODEL (default; recommended)
- hybrid — hard rules first; mini model only if ambiguous
- rules  — rules only (no LLM)
- off    — process everything (no gate)
"""
from __future__ import annotations

import logging
import os
import re
from typing import Optional

import httpx

logger = logging.getLogger("providers.google.triage")


def triage_mode() -> str:
    # Default hybrid: rules short-circuit; mini only when ambiguous
    return (os.getenv("GMAIL_TRIAGE_MODE", "hybrid") or "hybrid").strip().lower()


def triage_model() -> str:
    return os.getenv("OPENAI_TRIAGE_MODEL", "gpt-4o-mini")


# Promotional / marketing — hard IGNORE (block before agent spawn)
_PROMO_PATTERNS = [
    r"\bunsubscribe\b",
    r"\bnewsletter\b",
    r"\bmarketing\b",
    r"\bpromotion(s|al)?\b",
    r"\b% off\b",
    r"\bfree shipping\b",
    r"\bview in browser\b",
    r"\bopt[- ]?out\b",
    r"\bemail preferences\b",
    r"\bmanage (your )?subscription\b",
    r"\bspecial offer\b",
    r"\blimited[- ]time\b",
    r"\bflash sale\b",
    r"\bdiscount code\b",
    r"\bcoupon\b",
    r"\bdeal of the (day|week)\b",
    r"\bcongrats!? you('re| are) (selected|invited)\b",
    r"\bbuilt for startups\b",
    r"\bbanking program\b",
    r"\bopen (an? )?account (today|now)\b",
    r"\bstart(ing)? (your )?(free )?trial\b",
    r"\bupgrade (your|to)\b.*\bplan\b",
    r"\bproduct (launch|update|announcement)\b",
    r"\bwe('re| are) (hiring|excited to announce)\b",
    r"\bnewsletter@",
    r"\bmarketing@",
    r"\bpromo@",
    r"\boffers@",
]

# Soft promo signals — need another hit or salesy subject (noreply alone must not block invoices)
_SOFT_PROMO_SENDER = re.compile(
    r"no[- ]?reply@|noreply@|donotreply@|do-not-reply@",
    re.I,
)

# Infra / system noise
_INFRA_PATTERNS = [
    r"\bmailer-daemon@",
    r"\bpostmaster@",
    r"\bserver (error|down|issue|alert|outage)\b",
    r"\b(disk|cpu|memory|ram) (usage|alert|critical|warning)\b",
    r"\b(high|critical) (cpu|memory|load|latency)\b",
    r"\b(outage|incident|pagerduty|datadog|newrelic|sentry|grafana|prometheus)\b",
    r"\b(ci/?cd|build failed|pipeline failed|github actions|gitlab ci)\b",
    r"\b(ssl|certificate) (expir|error|alert)\b",
    r"\b(uptime|downtime|health check)\b",
    r"\b(firewall|intrusion|brute.?force)\b",
    r"\b(aws|gcp|azure).{0,40}(alarm|alert|billing notification)\b",
    r"\bsecurity alert\b.*\b(sign[- ]?in|new device|suspicious)\b",
]

# Echoes of our own Drive/Docs/Sheets/Slides actions — not real inbound asks.
# Sharing a Doc with the twin mailbox generates "Document shared with you" from Google.
_SELF_ECHO_PATTERNS = [
    r"drive-shares(?:-dm)?-noreply@google\.com",
    r"drive-shares-noreply@google\.com",
    r"comments-noreply@google\.com",
    r"@docs\.google\.com\b",
    r"\(via google (?:docs|drive|sheets|slides)\)",
    r"\bdocument shared with you\b",
    r"\binvited you to (?:view|edit|comment on)\b",
    r"\bhas shared (a |an |the )?(?:document|file|folder|spreadsheet|presentation)\b",
]

_IGNORE_PATTERNS = _PROMO_PATTERNS + _INFRA_PATTERNS + _SELF_ECHO_PATTERNS


def is_self_echo(sender: str, subject: str, snippet: str = "") -> bool:
    """True for Google Drive/Docs share/comment notifications (not human asks)."""
    blob = f"{sender}\n{subject}\n{snippet}".lower()
    return any(re.search(pat, blob, re.I) for pat in _SELF_ECHO_PATTERNS)

# Strong allow — real work signals (beats soft promo; hard promo patterns still block pure marketing)
_ALWAYS_PROCESS_PATTERNS = [
    r"\binvitation\b",
    r"\binvite\b",
    r"\bcalendar\b",
    r"\bmeeting\b",
    r"\bschedule\b",
    r"\brsvp\b",
    r"\bzoom\.us|meet\.google|teams\.microsoft\b",
    r"\bdeadline\b",
    r"\baction required\b",
    r"\bplease (reply|respond|confirm)\b",
    r"\binvoice\b",
    r"\bpayment due\b",
    r"\binterview\b",
    r"\breschedule\b",
    r"\bassignment\b",
    r"\brubric\b",
    r"\bsubmission\b",
    # Human follow-ups the twin can land in Tasks / mail / calendar
    r"\bproject completion\b",
    r"\bregarding .{0,40}\b(project|task|deadline|completion|status)\b",
    r"\b(follow[- ]?up|followup)\b",
    r"\b(to[- ]?do|todo)\b",
    r"\bremind(er| me)?\b",
    r"\baction items?\b",
    r"\bstatus update\b",
    r"\bplease (handle|take care|add|track|note)\b",
    r"\b(can you|could you|need you to)\b",
]


def is_promotional(sender: str, subject: str, snippet: str) -> bool:
    """Hard block for marketing / promo / newsletter blasts."""
    blob = f"{sender}\n{subject}\n{snippet}".lower()
    # Real work keywords win over soft promo (e.g. invoice from noreply@)
    for pat in _ALWAYS_PROCESS_PATTERNS:
        if re.search(pat, blob, re.I):
            return False
    hits = sum(1 for pat in _PROMO_PATTERNS if re.search(pat, blob, re.I))
    if hits >= 1:
        return True
    if _SOFT_PROMO_SENDER.search(sender or ""):
        # noreply alone is not enough; need salesy language
        if re.search(
            r"\b(offer|sale|deal|promo|newsletter|unsubscribe|trial|upgrade|for you)\b",
            blob,
            re.I,
        ):
            return True
    if re.search(
        r"\b(for startups like yours|exclusive offer|don'?t miss|act now|"
        r"limited seats|claim your|unlock your|grow your business)\b",
        blob,
        re.I,
    ):
        return True
    return False


def rules_decide(
    sender: str,
    subject: str,
    snippet: str,
    user_id: int | None = None,
) -> Optional[bool]:
    """
    Return True/False if rules are confident, else None (ask mini model).
    """
    blob = f"{sender}\n{subject}\n{snippet}".lower()

    if is_promotional(sender, subject, snippet):
        return False

    # Before ALWAYS_PROCESS — "Assignment Evaluation" in a Drive share subject
    # must not wake a second agent after we shared the Doc ourselves.
    if is_self_echo(sender, subject, snippet):
        return False

    from plugins.executions.workspace_scope import out_of_workspace_reason

    # Skip only when the ask names a host/platform outside this user's connected scopes.
    if user_id and out_of_workspace_reason(blob, user_id=user_id):
        return False

    for pat in _INFRA_PATTERNS:
        if re.search(pat, blob, re.I):
            return False

    for pat in _ALWAYS_PROCESS_PATTERNS:
        if re.search(pat, blob, re.I):
            return True

    ignore_hits = sum(1 for pat in _IGNORE_PATTERNS if re.search(pat, blob, re.I))
    if ignore_hits >= 2:
        return False
    if ignore_hits >= 1 and re.search(r"noreply|no-reply|do-not-reply|mailer-daemon|postmaster", sender, re.I):
        return False

    return None


def _capability_line(connected_providers: list[str] | None, user_id: int | None = None) -> str:
    if connected_providers:
        return ", ".join(connected_providers)
    if user_id:
        try:
            from plugins.executions.workspace_scope import load_capabilities
            caps = load_capabilities(user_id)
            if caps.displays:
                return caps.summary()
        except Exception:
            pass
    return "no integrations connected"


async def llm_decide(
    client: httpx.AsyncClient,
    sender: str,
    subject: str,
    snippet: str,
    custom_instructions: str = "",
    connected_providers: list[str] | None = None,
    user_id: int | None = None,
) -> bool:
    """Always uses the configured mini triage model — never the main agent model."""
    openai_key = os.getenv("OPENAI_API_KEY")
    if not openai_key:
        logger.warning("No OPENAI_API_KEY for mini triage; defaulting to ignore")
        return False

    base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    model_name = triage_model()

    tools_line = _capability_line(connected_providers, user_id)

    user_bits = ""
    if custom_instructions.strip():
        user_bits = f"User directives (override defaults):\n{custom_instructions.strip()}\n"

    prompt = (
        "You are a cheap pre-filter before spawning an automation agent.\n"
        "Decide if this email is USEFUL to automate with the user's connected workspace tools.\n\n"
        f"Connected / available tools: {tools_line}\n\n"
        "ALWAYS reply NO for:\n"
        "- promotional, marketing, sales, newsletter, ads, bank/product pitches, "
        "startup offers, 'built for you' campaigns, cold outreach blasts\n"
        "- server / infra / CI / monitoring alerts with no action the connected tools can finish\n"
        "- anything that needs a platform or scope that is not in the connected list\n"
        "- system noise with no real workspace action\n"
        "- Google Drive/Docs/Sheets share or comment notifications "
        "(e.g. 'Document shared with you', drive-shares-noreply@google.com, "
        "'via Google Docs') — these are echoes of our own share, not new asks\n\n"
        "ALWAYS reply YES when a connected tool can finish it, including:\n"
        "- project / task / completion / status / follow-up mail → create or update a Google Task, "
        "reply in Gmail, or note it in Docs/Sheets\n"
        "- 'regarding the project completion', deadlines, reminders, action items, "
        "'can you / please handle' from a real person\n"
        "- assignment / evaluation / score requests (Sheets/Docs + reply)\n"
        "- meeting / calendar invites\n\n"
        "Reply YES only if the agent can finish it with the connected tools listed above.\n"
        "When unsure between promo and real human work: reply YES if Tasks, Gmail, Docs, "
        "Sheets, or Calendar are connected.\n\n"
        f"{user_bits}"
        f"From: {sender}\n"
        f"Subject: {subject}\n"
        f"Snippet: {(snippet or '')[:350]}\n\n"
        "Answer with exactly one word: YES or NO."
    )

    try:
        res = await client.post(
            f"{base_url}/chat/completions",
            headers={"Authorization": f"Bearer {openai_key}"},
            json={
                "model": model_name,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 3,
                "temperature": 0.0,
            },
            timeout=8.0,
        )
        if res.status_code != 200:
            logger.warning("Mini triage HTTP %s — ignoring email to save agent tokens", res.status_code)
            return False
        answer = (res.json()["choices"][0]["message"]["content"] or "").strip().upper()
        allow = answer.startswith("Y") or "YES" in answer
        logger.info("Mini triage (%s): %s → %s", model_name, answer, "ALLOW" if allow else "IGNORE")
        return allow
    except Exception as e:
        logger.warning("Mini triage failed (%s) — ignoring email to save agent tokens", e)
        return False


async def should_process_email(
    client: httpx.AsyncClient,
    sender: str,
    subject: str,
    snippet: str,
    custom_instructions: str = "",
    connected_providers: list[str] | None = None,
    user_id: int | None = None,
) -> bool:
    """
    Gate before spawning the Personal Assistant.
    Prefer mini-model judgment so expensive agent runs only happen for useful mail.
    """
    mode = triage_mode()
    if mode in ("off", "none", "disabled"):
        return True

    # Promo / infra hard reject first — zero tokens, never spawn agent
    decided = rules_decide(sender, subject, snippet, user_id=user_id)
    if decided is False:
        logger.info("Rules triage: IGNORE (promo/infra/noise)")
        return False

    if mode == "rules":
        return True if decided is None else decided

    if mode == "hybrid":
        if decided is not None:
            logger.info("Rules triage: %s", "ALLOW" if decided else "IGNORE")
            return decided
        return await llm_decide(
            client, sender, subject, snippet, custom_instructions, connected_providers, user_id
        )

    # mini (default): always ask the small model; rules only short-circuit hard NO above
    if decided is True and not custom_instructions:
        if os.getenv("GMAIL_TRIAGE_SKIP_MINI_ON_RULES", "false").lower() in ("1", "true", "yes"):
            return True

    return await llm_decide(
        client, sender, subject, snippet, custom_instructions, connected_providers, user_id
    )
