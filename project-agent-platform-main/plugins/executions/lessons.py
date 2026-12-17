"""
Mistake → lesson loop for the digital twin.

Classifies lessons as GLOBAL (platform/code/tooling any twin hits the same way)
or PRIVATE (owner preference, criteria, tone, party-specific rules).

Bounded: only a few *relevant* lessons enter each prompt.
"""
from __future__ import annotations

import logging
import os
import re
from typing import Optional, Tuple

logger = logging.getLogger("executions.lessons")

LESSON_CATEGORY = "mistake_lesson"
GLOBAL_LESSON_CATEGORY = "mistake_lesson_global"
LESSON_CATEGORIES = (LESSON_CATEGORY, GLOBAL_LESSON_CATEGORY)

# Distilled platform rules (kind → canonical text)
_CANONICAL_GLOBAL = {
    "access_share": (
        "mistake_lesson_global | access_share | "
        "Before emailing a file link, share that file with the recipient on the connected file provider "
        "so they can open it. Never send a link that returns Access Denied."
    ),
    "python_import": (
        "mistake_lesson_global | python_import | "
        "execute_python injects only get_secret(provider). "
        "Call the connected provider's API yourself (httpx is available). "
        "If an import fails, look the API up and call it over HTTP. Do not invent helper functions."
    ),
    "helper_api": (
        "mistake_lesson_global | helper_api | "
        "There are no vendor helpers. If a name is not defined, look up the connected provider's API "
        "and call it with get_secret(provider). Do not invent function names."
    ),
    "auth_token": (
        "mistake_lesson_global | auth_token | "
        "get_secret('provider') returns an OAuth access_token STRING. "
        "Send it the way that provider's API documents (usually Authorization: Bearer). "
        "Do not treat it as a dict or a client object."
    ),
    "same_thread_reply": (
        "mistake_lesson_global | same_thread_reply | "
        "A reply stays on the existing thread. Use that mail API's reply fields "
        "(thread id, In-Reply-To, References). A send with none of those starts a new conversation."
    ),
}


def lessons_enabled() -> bool:
    return os.getenv("AGENT_LESSONS_ENABLED", "true").strip().lower() in (
        "1", "true", "yes", "on",
    )


def _int_env(name: str, default: int) -> int:
    try:
        return max(1, int(os.getenv(name, str(default)).strip()))
    except Exception:
        return default


def recall_limit() -> int:
    return min(_int_env("AGENT_LESSONS_MAX_INJECT", 3), 5)


def recall_candidate_cap() -> int:
    return min(_int_env("AGENT_LESSONS_CANDIDATE_CAP", 24), 50)


def lesson_snip_chars() -> int:
    return min(_int_env("AGENT_LESSONS_SNIP_CHARS", 220), 360)


def lessons_block_char_budget() -> int:
    return min(_int_env("AGENT_LESSONS_BLOCK_CHARS", 900), 1500)


def min_relevance_score() -> int:
    return max(1, _int_env("AGENT_LESSONS_MIN_SCORE", 2))


# ---------------------------------------------------------------------------
# Scope classifier: GLOBAL platform vs PRIVATE owner
# ---------------------------------------------------------------------------

def _looks_like_tool_failure(result: str) -> bool:
    if not result:
        return False
    markers = (
        "[SYSTEM: PYTHON EXECUTION ERROR]",
        "[SYSTEM: CAPABILITY ERROR]",
        "[SYSTEM: APPROVAL ERROR]",
        "[SYSTEM: MEMORY ERROR]",
        "[SYSTEM: TOOL EXECUTION ERROR]",
        "[SYSTEM ERROR:",
        "Traceback:",
        "❌",
    )
    return any(m in result for m in markers)


def _looks_like_user_correction(text: str) -> bool:
    t = (text or "").strip().lower()
    if len(t) < 8:
        return False
    patterns = (
        r"\bthat('?s| is) wrong\b",
        r"\bfix(ed)?\b",
        r"\bdon'?t\b.+\bagain\b",
        r"\bnever\b.+\b(do|use|call)\b",
        r"\byou (made a )?mistake\b",
        r"\bincorrect\b",
        r"\binstead\b",
        r"\bshould (have|be|use)\b",
        r"\bnext time\b",
        r"\balways\b.+\b(use|pass|set|call)\b",
        r"\bremember (to|that)\b",
        r"\bcorrection\b",
        r"\bwrong (api|args?|parameter|sheet|doc)\b",
    )
    return any(re.search(p, t) for p in patterns)


def _private_owner_signals(text: str) -> bool:
    """Prefs / criteria / tone that belong only to this mailbox owner."""
    t = (text or "").lower()
    markers = (
        "work_criteria",
        "my preference",
        "i prefer",
        "for me",
        "always address me",
        "sign as",
        "my rubric",
        "my scale",
        "grade like",
        "tone of voice",
        "counterparty",
        "this student",
        "this client",
        "never share my",
        "private to me",
        "only for my",
    )
    return any(m in t for m in markers)


def classify_lesson_scope(
    text: str,
    *,
    tool_name: str = "",
) -> Tuple[bool, str]:
    """
    Decide GLOBAL vs PRIVATE and a short kind tag.

    GLOBAL — same sandbox / Google helpers / OAuth / sharing mechanics for every twin.
    PRIVATE — owner prefs, criteria, tone, party-specific policy (default for vague corrections).

    Returns (is_global, kind).
    """
    t = (text or "").lower()
    tool = (tool_name or "").lower()

    # Owner-specific always wins over platform heuristics
    if _private_owner_signals(t):
        return False, "owner_pref"

    # --- Same-thread reply mistakes (platform) ---
    if any(
        m in t
        for m in (
            "new conversation",
            "new thread",
            "different thread",
            "same_thread_reply",
            "gmail_reply_same_thread",
            "messages().send",
            "bare messages().send",
            "without threadid",
            "without thread id",
        )
    ):
        return True, "same_thread_reply"

    # --- Access / share (platform) ---
    if any(
        m in t
        for m in (
            "access denied",
            "need access",
            "request access",
            "you need access",
            "permission denied",
            "insufficient permissions",
            "insufficientpermission",
            "does not have permission",
            "cannot access",
            "can't access",
            "cant access",
            "unable to access",
            "http error 403",
            "httperror 403",
            "403 forbidden",
            "file is not shared",
            "hasn't been shared",
            "has not been shared",
            "sharing failed",
            "failed to share",
            "share_drive_file",
            "share before",
        )
    ):
        return True, "access_share"

    # --- Helper API misuse (platform) — check before generic python ---
    if any(
        m in t
        for m in (
            "unexpected keyword",
            "got an unexpected keyword",
            "takes no arguments",
            "missing required",
            "required positional",
            "ensure_sheet",
            "gmail_reply_same_thread",
            "find_google_sheet",
            "find_google_doc",
            "file_allowed_for_party",
            "list_file_permissions",
            "download_gmail_attachments",
            "google_service",
            "wrong helper",
            "unknown helper",
        )
    ):
        return True, "helper_api"

    # --- Auth / token shape (platform) ---
    if any(
        m in t
        for m in (
            "get_secret",
            "access_token",
            "credentials must be",
            "invalid_grant",
            "token as dict",
            "string token",
        )
    ):
        return True, "auth_token"

    # --- Python / sandbox code (platform) ---
    if tool == "execute_python" or any(
        m in t
        for m in (
            "importerror",
            "modulenotfounderror",
            "no module named",
            "nameerror",
            "cannot import",
            "import error",
            "syntaxerror",
            "typeerror",
            "attributeerror",
            "indentationerror",
            "[system: python execution error]",
            "traceback (most recent call last)",
        )
    ):
        if any(
            m in t
            for m in (
                "importerror",
                "modulenotfounderror",
                "no module named",
                "cannot import",
                "import error",
            )
        ):
            return True, "python_import"
        return True, "python_runtime"

    # --- Tool / system errors with no owner cue → treat as platform ---
    if _looks_like_tool_failure(text) or tool in (
        "execute_python",
        "request_approval",
        "save_memory",
    ):
        return True, "platform_tool"

    # Vague human corrections without platform markers → private by default
    return False, "owner_correction"


def is_platform_issue(text: str, tool_name: str = "") -> bool:
    """Public helper for runtime gates (e.g. scan inbound for Access Denied)."""
    is_global, _ = classify_lesson_scope(text, tool_name=tool_name)
    return is_global


# Back-compat alias used by runtime
def _looks_like_access_or_share_issue(text: str) -> bool:
    _, kind = classify_lesson_scope(text)
    return kind == "access_share"


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9_]{3,}", (text or "").lower()))


def _fingerprint(content: str) -> set[str]:
    drop = {
        "mistake_lesson", "mistake_lesson_global", "tool", "context", "avoid", "rule",
        "user_correction", "follow", "this", "correction", "future",
        "similar", "tasks", "repeat", "failure", "pattern", "do", "not",
        "access_share", "python_import", "python_runtime", "helper_api",
        "auth_token", "platform_tool", "owner_pref", "owner_correction",
    }
    return _tokens(content) - drop


def _distill_tool_lesson(
    tool: str,
    result: str,
    objective: str = "",
    *,
    is_global: bool,
    kind: str,
) -> str:
    if is_global and kind in _CANONICAL_GLOBAL:
        return _CANONICAL_GLOBAL[kind]
    err = (result or "").strip()
    if "[HINT]" in err:
        body = err.split("[HINT]", 1)[-1].strip()[:280]
    else:
        lines = [ln.strip() for ln in err.splitlines() if ln.strip()]
        interesting = [
            ln for ln in lines
            if not ln.startswith("File ") and "site-packages" not in ln
        ]
        body = " | ".join(interesting[-3:])[:280]
    obj_bit = (objective or "").replace("\n", " ")[:80]
    prefix = GLOBAL_LESSON_CATEGORY if is_global else LESSON_CATEGORY
    return (
        f"{prefix} | {kind} | tool={tool} | "
        f"context={obj_bit} | "
        f"avoid: {body} | "
        f"do not repeat this failure pattern."
    )


def _distill_user_lesson(
    user_text: str,
    objective: str = "",
    *,
    is_global: bool,
    kind: str,
) -> str:
    if is_global and kind in _CANONICAL_GLOBAL:
        return _CANONICAL_GLOBAL[kind]
    obj_bit = (objective or "").replace("\n", " ")[:80]
    prefix = GLOBAL_LESSON_CATEGORY if is_global else LESSON_CATEGORY
    return (
        f"{prefix} | {kind} | user_correction | "
        f"context={obj_bit} | "
        f"rule: {(user_text or '').strip()[:280]} | "
        f"follow this correction on future similar tasks."
    )


def _is_near_duplicate(
    db,
    *,
    organization_id: int,
    user_id: Optional[int],
    content: str,
    category: str,
    is_global: bool,
) -> bool:
    from plugins.memory.models import AgentMemory
    from sqlalchemy import or_

    new_fp = _fingerprint(content)
    if len(new_fp) < 3:
        return False
    q = db.query(AgentMemory).filter(
        AgentMemory.organization_id == organization_id,
        AgentMemory.category == category,
    )
    if is_global:
        q = q.filter(AgentMemory.user_id == None)  # noqa: E711
    else:
        q = q.filter(
            or_(AgentMemory.user_id == user_id, AgentMemory.user_id == None)  # noqa: E711
        )
    recent = q.order_by(AgentMemory.id.desc()).limit(30).all()
    for m in recent:
        old = _fingerprint(m.content or "")
        if not old:
            continue
        overlap = len(new_fp & old) / max(len(new_fp | old), 1)
        if overlap >= 0.72:
            logger.info("Skipping near-duplicate %s (overlap=%.2f)", category, overlap)
            return True
    return False


def save_lesson(
    db,
    *,
    organization_id: int,
    user_id: int,
    content: str,
    is_global: bool = False,
) -> Optional[int]:
    if not lessons_enabled() or not db or not content or not organization_id:
        return None
    if not is_global and not user_id:
        return None
    category = GLOBAL_LESSON_CATEGORY if is_global else LESSON_CATEGORY
    try:
        if _is_near_duplicate(
            db,
            organization_id=organization_id,
            user_id=user_id,
            content=content,
            category=category,
            is_global=is_global,
        ):
            return None
        from plugins.memory.service import MemoryService
        service = MemoryService(db)
        mem = service.save_memory(
            organization_id=organization_id,
            user_id=None if is_global else user_id,
            content=content[:800],
            category=category,
        )
        scope = "GLOBAL" if is_global else "PRIVATE"
        logger.info("Saved %s lesson id=%s (%s)", category, mem.id, scope)
        return mem.id
    except Exception as e:
        logger.warning("Failed saving lesson: %s", e)
        return None


def maybe_save_tool_failure_lesson(
    db,
    *,
    organization_id: int,
    user_id: int,
    tool_name: str,
    result: str,
    objective: str = "",
) -> None:
    if "WAITING FOR INTEGRATION" in (result or "") or "HALT_FOR_AUTH" in (result or ""):
        return
    is_global, kind = classify_lesson_scope(result, tool_name=tool_name)
    # Only persist if it looks like a real failure / platform signal
    if not _looks_like_tool_failure(result) and kind not in (
        "access_share",
        "python_import",
        "python_runtime",
        "helper_api",
        "auth_token",
        "same_thread_reply",
    ):
        return
    lesson = _distill_tool_lesson(
        tool_name, result, objective, is_global=is_global, kind=kind
    )
    save_lesson(
        db,
        organization_id=organization_id,
        user_id=user_id,
        content=lesson,
        is_global=is_global,
    )


def maybe_save_user_correction_lesson(
    db,
    *,
    organization_id: int,
    user_id: int,
    user_text: str,
    objective: str = "",
) -> None:
    is_global, kind = classify_lesson_scope(user_text)
    # Platform inbound (Access Denied, import coaching, etc.) OR explicit correction
    if kind not in (
        "access_share",
        "python_import",
        "python_runtime",
        "helper_api",
        "auth_token",
        "same_thread_reply",
        "platform_tool",
    ) and not _looks_like_user_correction(user_text):
        return
    lesson = _distill_user_lesson(
        user_text, objective, is_global=is_global, kind=kind
    )
    save_lesson(
        db,
        organization_id=organization_id,
        user_id=user_id,
        content=lesson,
        is_global=is_global,
    )


def _boost_tokens_for_query(query: str) -> set[str]:
    """Light domain bias so relevant global kinds surface without dumping all of them."""
    t = (query or "").lower()
    extra: set[str] = set()
    if any(c in t for c in ("sheet", "doc", "drive", "link", "share", "file", "access")):
        extra |= {"share", "access", "drive", "link", "file"}
    if any(c in t for c in ("python", "code", "script", "execute", "import", "sandbox")):
        extra |= {"python", "import", "execute_python", "sandbox", "helper"}
    if any(c in t for c in ("token", "auth", "oauth", "secret", "credential")):
        extra |= {"get_secret", "access_token", "oauth", "credentials"}
    return extra


def recall_lessons(
    db,
    *,
    organization_id: int,
    user_id: int,
    query: str,
    limit: int | None = None,
) -> list[str]:
    """Relevant private + org-global lessons only — not the full mistake history."""
    if not lessons_enabled() or not db or not organization_id or not user_id:
        return []
    limit = limit if limit is not None else recall_limit()
    snip = lesson_snip_chars()
    min_score = min_relevance_score()
    try:
        from plugins.memory.models import AgentMemory
        from sqlalchemy import or_

        tagged = (
            db.query(AgentMemory)
            .filter(
                AgentMemory.organization_id == organization_id,
                AgentMemory.category.in_(LESSON_CATEGORIES),
                or_(AgentMemory.user_id == user_id, AgentMemory.user_id == None),  # noqa: E711
            )
            .order_by(AgentMemory.id.desc())
            .limit(recall_candidate_cap())
            .all()
        )
        if not tagged:
            return []

        q_tokens = _tokens(query) | _boost_tokens_for_query(query)
        if len(q_tokens) < 2:
            return []

        scored: list[tuple[int, int, object]] = []
        for m in tagged:
            c_tokens = _tokens(m.content or "")
            score = len(q_tokens & c_tokens)
            is_global = (m.category == GLOBAL_LESSON_CATEGORY) or (m.user_id is None)
            content_l = (m.content or "").lower()
            # Soft boost when job domain matches lesson kind
            if is_global and score > 0:
                if "access_share" in content_l and any(
                    x in q_tokens for x in ("share", "access", "drive", "link")
                ):
                    score = max(score, min_score)
                if "python" in content_l and any(
                    x in q_tokens for x in ("python", "import", "execute_python", "code")
                ):
                    score = max(score, min_score)
            if score >= min_score:
                scored.append((score, 1 if is_global else 0, m))
        scored.sort(key=lambda x: (x[0], x[1], x[2].id), reverse=True)

        picks: list[str] = []
        seen_fps: list[set[str]] = []
        for _, _, m in scored:
            text = (m.content or "")[:snip]
            fp = _fingerprint(text)
            if any(len(fp & old) / max(len(fp | old), 1) >= 0.65 for old in seen_fps):
                continue
            picks.append(text)
            seen_fps.append(fp)
            if len(picks) >= limit:
                break
        return picks
    except Exception as e:
        logger.warning("Lesson recall failed: %s", e)
        return []


def format_lessons_block(lessons: list[str]) -> str:
    if not lessons:
        return ""
    budget = lessons_block_char_budget()
    header = "Past lessons (MUST follow — only these; do not repeat):\n"
    lines: list[str] = []
    used = len(header)
    for L in lessons:
        line = f"- {L}"
        if used + len(line) + 1 > budget:
            break
        lines.append(line)
        used += len(line) + 1
    if not lines:
        return ""
    return header + "\n".join(lines)
