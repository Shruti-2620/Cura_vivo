"""Chat transcript helpers — keep UI/runtime messages clean and plan-nudge accurate."""
from __future__ import annotations

import re


def synthesize_closing(messages: list) -> str:
    """Build a short human closing from the last successful capability / tool result."""
    for m in reversed(messages or []):
        if not isinstance(m, dict) or m.get("role") != "tool":
            continue
        content = str(m.get("content") or "")
        if "CAPABILITY SUCCESS" not in content and "PYTHON EXECUTION SUCCESS" not in content:
            continue
        first = content.split("\n", 1)[0].strip()
        # Prefer a tasks/docs link if present
        link = re.search(r"https?://\S+", content)
        title = re.search(r'"title"\s*:\s*"([^"]+)"', content) or re.search(
            r"(?i)\btitle=([^\s,}{&]+)", content
        )
        tid = re.search(r"\bid=([A-Za-z0-9_\-]+)", content)
        bits = []
        if "tasks.tasks.insert" in content:
            bits.append("Created the Google Task")
            if title:
                bits.append(f'“{title.group(1)}”')
            elif tid:
                bits.append(f"(id {tid.group(1)})")
            # Prefer tasks.google.com link over selfLink API URL
            task_link = re.search(r"https://tasks\.google\.com/\S+", content)
            use = task_link or link
            if use:
                bits.append(f"— {use.group(0).rstrip('.,)')}")
            return " ".join(bits) + "."
        if "messages.send" in content or "sent message_id" in content.lower():
            return f"Email sent successfully. {first}"
        if "permissions.create" in content:
            return "Shared successfully. " + (f"Link: {link.group(0)}" if link else first)
        if "files.create" in content or "documents.create" in content:
            return "Document created. " + (f"Open: {link.group(0)}" if link else first)
        # Generic: first success line without JSON
        clean = re.sub(r"\{.*\}\s*$", "", first, flags=re.S).strip()
        return clean or "The last step succeeded."
    return ""


def close_todo_checklist(db, execution_id) -> None:
    """Mark non-failed sticky checklist rows completed when the run finishes."""
    if not db or not execution_id:
        return
    try:
        from plugins.executions.models import Execution
        from sqlalchemy.orm.attributes import flag_modified

        ex = db.query(Execution).filter(Execution.id == int(execution_id)).first()
        if not ex or not ex.todo or not isinstance(ex.todo.plan_data, dict):
            return
        pd = dict(ex.todo.plan_data)
        cl = pd.get("checklist")
        if not isinstance(cl, list) or not cl:
            return
        changed = False
        new_cl = []
        for item in cl:
            if not isinstance(item, dict):
                new_cl.append({"task": str(item), "status": "completed"})
                changed = True
                continue
            row = dict(item)
            if row.get("status") not in ("completed", "failed"):
                row["status"] = "completed"
                changed = True
            new_cl.append(row)
        if not changed:
            return
        pd["checklist"] = new_cl
        ex.todo.plan_data = pd
        flag_modified(ex.todo, "plan_data")
        db.commit()
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass


def is_plan_not_result(text: str) -> bool:
    """The model described what it would do and never did it."""
    blob = (text or "").strip()
    if len(blob) < 20:
        return False
    low = blob.lower()
    # Soft closings ("let me know") are not plans — do not match bare "let me".
    if re.search(r"\blet me know\b", low) and not re.search(
        r"\b(i will|i'll|i am going to|i'm going to|next,? i(?:'ll| will)?)\b",
        low,
    ):
        return False
    if re.search(r"\b(outcome|path|proof|plan|steps?)\s*[:\-]", low):
        return True
    return bool(
        re.search(
            r"\b(i will|i'll|i am going to|i'm going to|next,? i(?:'ll| will)?|let me (?:create|add|send|call|run|insert|update))\b",
            low,
        )
    )


def append_assistant(messages: list, content: str) -> None:
    """Append an assistant bubble only when it is not a repeat of the last solid one."""
    text = (content or "").strip()
    if not text:
        return
    for m in reversed(messages or []):
        if not isinstance(m, dict) or m.get("live"):
            continue
        if m.get("role") == "assistant":
            prev = (m.get("content") or "").strip()
            if prev == text and not m.get("tool_calls"):
                return
        break
    messages.append({"role": "assistant", "content": content})


def clean_stored_messages(messages: list) -> list:
    """Drop live/thinking ephemera and consecutive duplicate assistant bubbles."""
    out: list = []
    for m in messages or []:
        if not isinstance(m, dict) or m.get("live"):
            continue
        content = m.get("content")
        if m.get("role") == "assistant" and isinstance(content, str):
            trimmed = content.strip()
            if (
                trimmed.startswith("🤔 Thinking")
                or trimmed.startswith("⚡ Executing")
                or trimmed.startswith("⚡ Preparing")
                or trimmed.startswith("Executing ")
            ):
                continue
            if (
                out
                and out[-1].get("role") == "assistant"
                and not out[-1].get("tool_calls")
                and not m.get("tool_calls")
                and (out[-1].get("content") or "").strip() == trimmed
                and trimmed
            ):
                continue
        out.append(m)
    return out


def prior_tool_success(messages: list) -> bool:
    return any(
        isinstance(m, dict)
        and m.get("role") == "tool"
        and "CAPABILITY SUCCESS" in str(m.get("content") or "")
        for m in (messages or [])
    )


def is_clarifying_user_turn(messages: list) -> bool:
    """Owner asked a short question — a text answer is not an unfinished plan."""
    for m in reversed(messages or []):
        if not isinstance(m, dict) or m.get("role") != "user":
            continue
        raw = str(m.get("content") or "").strip()
        if raw.startswith("[SYSTEM:"):
            continue
        low = raw.lower()
        if low.startswith("[user reply]"):
            low = low.split("\n", 1)[-1].strip()
        if len(low) > 160:
            return False
        return ("?" in low) or low.startswith(
            ("what ", "what's", "whats ", "which ", "who ", "where ", "how ", "when ")
        )
    return False
