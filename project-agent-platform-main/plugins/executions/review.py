"""Review plans and final answers before they are accepted.

One cheap-model pass. If a plan is weak, it is revised once and that revision
is what gets stored. If a final answer is weak, the agent must fix it before
the run is marked complete.
"""
from __future__ import annotations

import json
import logging
import os
import re

logger = logging.getLogger("executions.review")

_ENABLED = os.getenv("AGENT_REVIEW_ENABLED", "true").lower() in ("1", "true", "yes")


def _client():
    from openai import OpenAI
    key = os.getenv("OPENAI_API_KEY")
    if not key:
        return None
    return OpenAI(api_key=key, base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"))


def _model() -> str:
    from plugins.providers.google.triage import triage_model
    return triage_model()


def _parse_json(text: str) -> dict | None:
    raw = (text or "").strip()
    if raw.startswith("```"):
        raw = raw.split("```", 2)[1] if "```" in raw else raw
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def _speed() -> bool:
    return os.getenv("AGENT_SPEED_MODE", "true").lower() in ("1", "true", "yes", "on")


def _ask(system: str, user: str, max_tokens: int = 280) -> dict | None:
    if not _ENABLED:
        return None
    client = _client()
    if not client:
        return None
    try:
        res = client.chat.completions.create(
            model=_model(),
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user[:2500]},
            ],
            temperature=0,
            max_tokens=max_tokens,
            timeout=8,
        )
        return _parse_json(res.choices[0].message.content or "")
    except Exception as e:
        logger.warning("Review call failed: %s", e)
        return None


def _capability_line(user_id: int | None, db=None) -> str:
    if not user_id:
        return "unknown — only use tools that are actually connected"
    try:
        from plugins.executions.workspace_scope import load_capabilities
        caps = load_capabilities(user_id, db)
        return caps.summary()
    except Exception:
        return "unknown — only use tools that are actually connected"


def _is_internal_step(text: str) -> bool:
    blob = (text or "").strip().lower()
    if not blob:
        return True
    return any(
        phrase in blob
        for phrase in (
            "fast path",
            "direct personal assistant execution",
            "skip orchestrator",
        )
    )


def _normalize_plan(plan: dict, objective: str, user_tz: str) -> dict:
    agents = plan.get("agents") if isinstance(plan.get("agents"), list) else []
    steps = plan.get("steps") if isinstance(plan.get("steps"), list) else []
    clean_steps = []
    for step in steps:
        text = step if isinstance(step, str) else (step.get("task") or step.get("text") or "")
        text = str(text).strip()
        if text and not _is_internal_step(text):
            clean_steps.append(text)
    # Do not turn an internal workflow label into a user-facing checklist.

    checklist = [{"task": step, "status": "pending"} for step in clean_steps[:8]]
    out = {
        "intent_extracted": str(plan.get("intent_extracted") or objective)[:400],
        "memory_fact": plan.get("memory_fact"),
        "workflow_summary": str(plan.get("workflow_summary") or "").strip(),
        "steps": clean_steps[:8],
        "checklist": checklist,
        "agents": agents[:4],
        "required_inputs": plan.get("required_inputs") if isinstance(plan.get("required_inputs"), list) else [],
        "user_timezone": plan.get("user_timezone") or user_tz,
        "reviewed": True,
    }
    if plan.get("fast_path"):
        out["fast_path"] = True
    return out


def _plan_needs_model(plan: dict) -> bool:
    """Skip the extra model call when the draft already has concrete steps."""
    if not _speed():
        return True
    steps = plan.get("steps") if isinstance(plan.get("steps"), list) else []
    summary = str(plan.get("workflow_summary") or "").strip()
    return len(steps) < 2 and len(summary) < 40


def review_plan(objective: str, plan: dict, user_id: int | None = None, db=None, user_tz: str = "UTC") -> dict:
    """Return a revised plan. Skips the model when the draft is already usable."""
    if not isinstance(plan, dict):
        plan = {}
    if not _plan_needs_model(plan):
        return _normalize_plan(plan, objective, user_tz)

    connected = _capability_line(user_id, db)
    verdict = _ask(
        "You check task plans before an agent is allowed to run. "
        "A plan is acceptable only if it: matches this exact objective, has concrete ordered steps, "
        "names for each step the evidence that proves it (an id, link, status, or value), "
        "uses only the connected capabilities, looks things up rather than asking when a tool could find them, "
        "and ends in a result the user can see. "
        "Reject busywork steps that produce nothing the next step needs. "
        "If it fails, rewrite it. Return JSON only: "
        '{"ok": true|false, "issues": ["..."], "plan": {'
        '"intent_extracted": "", "workflow_summary": "", "steps": ["..."], '
        '"required_inputs": [{"key": "", "question": ""}], "memory_fact": null}}',
        f"Connected capabilities: {connected}\n"
        f"Objective:\n{objective}\n\n"
        f"Draft plan:\n{json.dumps(plan, default=str)[:6000]}",
    )
    if not verdict:
        return _normalize_plan(plan, objective, user_tz)

    revised = verdict.get("plan") if isinstance(verdict.get("plan"), dict) else None
    if verdict.get("ok") is True and not revised:
        revised = plan
    if not revised:
        revised = plan
    revised["review_issues"] = verdict.get("issues") or []
    revised["review_ok"] = bool(verdict.get("ok"))
    # Keep agent prompts from the original if the reviewer dropped them
    if not revised.get("agents") and plan.get("agents"):
        revised["agents"] = plan.get("agents")
    return _normalize_plan(revised, objective, user_tz)


def review_draft(objective: str, draft: str, user_id: int | None = None, db=None) -> tuple[bool, str]:
    """Check an approval draft. Model only when the draft is too thin to approve."""
    text = (draft or "").strip()
    if len(text) < 30:
        return False, "Draft is too short. Say what will change and on which connected surface."
    if _speed() and len(text) >= 80:
        return True, ""

    connected = _capability_line(user_id, db)
    verdict = _ask(
        "You check a write/send draft before the owner sees it. "
        "Reject if it does not match the objective, invents a destination, "
        "uses a platform that is not connected, or is too vague to approve. "
        'Return JSON only: {"ok": true|false, "issues": ["short issue"]}',
        f"Connected capabilities: {connected}\n"
        f"Objective:\n{objective}\n\n"
        f"Draft:\n{(draft or '')[:4000]}",
        max_tokens=250,
    )
    if not verdict:
        return True, ""
    if verdict.get("ok"):
        return True, ""
    issues = verdict.get("issues") or ["Draft does not match the objective."]
    return False, "; ".join(str(i) for i in issues[:4])


def review_final(objective: str, result: str, evidence: str) -> tuple[bool, str]:
    """Code checks first. The triage model runs only when those checks cannot decide."""
    from plugins.executions.evidence import gate_final

    text = (result or "").strip()
    ok, issue = gate_final(text, evidence, objective=objective)
    if not ok:
        return False, issue
    # Grounded and specific: no second model.
    if len(text) >= 40 and _speed():
        return True, ""

    verdict = _ask(
        "You check an agent's final answer before it is shown as complete. "
        "Reject if it does not answer the objective or leaves the user without the result. "
        "If you cannot tell, return ok false. "
        'Return JSON only: {"ok": true|false, "issues": ["short issue"]}',
        f"Objective:\n{objective}\n\n"
        f"Final answer:\n{text[:2500]}\n\n"
        f"Tool evidence:\n{(evidence or 'none')[:4000]}",
        max_tokens=250,
    )
    if not verdict or verdict.get("ok") is not True:
        issues = (verdict or {}).get("issues") or ["Final answer is not proven. State only what the tool returned."]
        return False, "; ".join(str(i) for i in issues[:4])
    return True, ""
