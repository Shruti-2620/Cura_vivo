from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel
import asyncio
import base64
import json
import logging
import os
import re
import time
from sqlalchemy.orm.attributes import flag_modified

from app.database.database import SessionLocal
from app.database.models import User
from plugins.organizations.models import OrganizationMembership
from plugins.todos.models import TODO
from plugins.executions.models import Execution
from plugins.executions.launcher import launch_execution
from plugins.agents.models import AgentDefinition
from plugins.providers.google.models import GoogleWatchChannel
from plugins.providers.google.gmail_helpers import (
    list_history_message_ids,
    fetch_recent_inbox_message_ids,
    fetch_message,
    extract_message_meta,
    load_inbound_materials,
    format_materials_block,
)
from plugins.providers.google.triage import should_process_email, is_promotional, is_self_echo
from plugins.agents.nango_client import NangoClient
import httpx

logger = logging.getLogger("providers.google.webhooks")

google_webhook_router = APIRouter(prefix="", tags=["Google Webhooks"])


class PubSubMessage(BaseModel):
    data: str
    messageId: str
    publishTime: str


class PubSubRequest(BaseModel):
    message: PubSubMessage
    subscription: str


# Pub/Sub often delivers a burst of historyIds for the same mailbox. Coalesce so we
# don't stampede Gmail/Nango with dozens of parallel history.list calls.
_pending_history: dict[str, str] = {}
_running_mailboxes: set[str] = set()
_coalesce_lock = asyncio.Lock()


def _history_id_ge(a: str, b: str) -> bool:
    try:
        return int(a) >= int(b)
    except (TypeError, ValueError):
        return str(a) >= str(b)


async def enqueue_google_webhook(email_address: str, history_id: str) -> None:
    """One active sync per mailbox; keep only the newest pending historyId."""
    email_key = (email_address or "").lower().strip()
    hid = str(history_id)
    start_runner = False
    async with _coalesce_lock:
        prev = _pending_history.get(email_key)
        if prev is None or _history_id_ge(hid, prev):
            _pending_history[email_key] = hid
        if email_key not in _running_mailboxes:
            _running_mailboxes.add(email_key)
            start_runner = True
        else:
            logger.debug(
                "Gmail webhook coalesced for %s → pending history %s",
                email_address,
                _pending_history[email_key],
            )
    if not start_runner:
        return

    coalesce_sec = float(os.getenv("GMAIL_WEBHOOK_COALESCE_SEC", "0.5"))
    try:
        while True:
            async with _coalesce_lock:
                next_hid = _pending_history.pop(email_key, None)
            if next_hid is None:
                break
            await process_google_webhook(email_address, next_hid)
            # Brief window so a burst collapses into one follow-up sync
            if coalesce_sec > 0:
                await asyncio.sleep(coalesce_sec)
    finally:
        async with _coalesce_lock:
            _running_mailboxes.discard(email_key)
            leftover = _pending_history.get(email_key)
        if leftover is not None:
            asyncio.create_task(enqueue_google_webhook(email_address, leftover))


def _todo_title(msg_id: str) -> str:
    return f"Incoming Gmail Event ({msg_id})"


def _dedup_title(msg_id: str) -> str:
    return f"__GMAIL_DEDUP__({msg_id})"


def _claim_todo(db, org_id: int, user_id: int, agent_id: int, msg_id: str, description: str = "") -> TODO | None:
    """Insert a claim TODO; return None if already claimed (dedup)."""
    title = _todo_title(msg_id)
    existing = db.query(TODO).filter(TODO.title == title).first()
    if existing:
        return None
    # Also treat merge-markers as claims
    if db.query(TODO).filter(TODO.title == _dedup_title(msg_id)).first():
        return None
    todo = TODO(
        organization_id=org_id,
        created_by=user_id,
        title=title,
        description=description or "Processing…",
        status="EXECUTING",
        agent_id=agent_id,
    )
    db.add(todo)
    try:
        db.commit()
        db.refresh(todo)
        return todo
    except Exception:
        db.rollback()
        return None


def _build_objective(
    email_address: str,
    msg_id: str,
    meta: dict,
    history_id: str,
) -> str:
    att_detail = meta.get("attachments") or "None"
    parts = meta.get("attachment_parts") or []
    if parts:
        att_detail = "; ".join(
            f"{p.get('filename')} ({p.get('mime_type')}, id={p.get('attachment_id')})"
            for p in parts[:8]
        )
    return (
        f"DIGITAL TWIN — act as the mailbox owner ({email_address}).\n"
        f"msg_id={msg_id} thread_id={meta.get('thread_id')} history={history_id}\n"
        f"Message-ID: {meta.get('message_id_hdr')}\n"
        f"In-Reply-To: {meta.get('in_reply_to')}\n"
        f"From: {meta['sender']}\n"
        f"To: {meta.get('to')}\n"
        f"Subject: {meta['subject']}\n"
        f"Snippet: {meta['snippet'][:500]}\n"
        f"Attachments: {att_detail}\n"
        "Required behavior (dynamic — adapt to THIS email’s intent; any domain):\n"
        "0) UNDERSTAND FIRST: read the body + INBOUND MATERIALS below. "
        "Name the ask in one line (who / what deliverable / what decision). "
        "Do not create empty templates or placeholder docs.\n"
        "0b) Deadline / project completion / follow-up / reminder / action item "
        "with no evaluation ask → Google Task (tasks.tasks.insert) with due if dated, "
        "then a short in-thread reply. Do NOT invent a Doc or Sheet for that.\n"
        "1) Infer what they want; identify the subject-of-work party "
        "(named in body/PDF if From is an intermediary; else From).\n"
        "2) Parse attachments (already extracted below when possible); fingerprint this work type "
        "(title/topic/type from subject+files).\n"
        "3) Decisions/scores/process: recall work_criteria memories — reuse ONLY on clear "
        "fingerprint match. Different document/topic → do NOT reuse; use THIS mail’s materials "
        "or ask once for THIS work type, then save_memory a new work_criteria entry. "
        "Handle / take care / out of N → act now with the correct policy; "
        "update that party’s Sheet/Doc only; reply in-thread with outcome + brief rationale.\n"
        "4) On a connected file provider, find or create a file for this party only — never mix counterparties’ files. "
        "If they asked for comments/score/evaluation, the Doc body must contain YOUR real judgment "
        "grounded in the materials — never '[Insert …]' placeholders.\n"
        "Share it before mailing the link.\n"
        "5) ONE request_approval when mutating/sending. Reply on this thread "
        f"(msg_id={msg_id}, thread_id={meta.get('thread_id')}). "
        "A send with no thread id starts a new conversation.\n"
        "6) Never ask the owner which file to use — find for this party or create."
    )


def _gmail_workflow_context(
    *,
    history_id: str,
    email_address: str,
    msg_id: str,
    meta: dict,
    objective: str,
    user_directives: str | None = None,
    extra_objective: str = "",
) -> dict:
    """Thread ids + RFC Message-ID so capability mail recipes can reply in-thread."""
    obj = objective
    if extra_objective:
        obj = f"{objective}\n\n{extra_objective}"
    ctx = {
        "trigger": "gmail_push_notification",
        "history_id": history_id,
        "email_address": email_address,
        "gmail_message_id": msg_id,
        "gmail_thread_id": meta.get("thread_id"),
        "thread_id": meta.get("thread_id"),
        "message_id_hdr": meta.get("message_id_hdr"),
        "rfc_message_id": meta.get("message_id_hdr"),
        "inbound_subject": meta.get("subject") or "",
        "objective": obj,
    }
    if user_directives:
        ctx["user_directives"] = user_directives
    return ctx


def _parse_plan_data(raw) -> dict:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {}
        except Exception:
            return {}
    return {}


def _is_thread_reply(meta: dict) -> bool:
    """Inbound follow-up in an existing conversation — never mini-triage away."""
    subj = (meta.get("subject") or "").strip()
    if meta.get("in_reply_to"):
        return True
    if re.match(r"^(re|fwd|fw)\s*:", subj, re.I):
        return True
    return False


def _normalize_subject(subject: str) -> str:
    s = (subject or "").strip().lower()
    while True:
        nxt = re.sub(r"^(re|fwd|fw)\s*:\s*", "", s)
        if nxt == s:
            break
        s = nxt
    return s.strip()


def _find_todo_by_thread(db, user_id: int, org_id: int, thread_id: str, subject: str | None = None) -> TODO | None:
    """Match an open Task Board todo for this Gmail thread (replies must not re-triage)."""
    if not thread_id and not subject:
        return None

    want_subj = _normalize_subject(subject or "")

    def _match_from_todo(todo: TODO) -> TODO | None:
        title = todo.title or ""
        pd = _parse_plan_data(todo.plan_data)
        if title.startswith("__GMAIL_DEDUP__"):
            merged = pd.get("merged_into_todo_id")
            if thread_id and merged and pd.get("gmail_thread_id") == thread_id:
                parent = db.query(TODO).filter(TODO.id == merged).first()
                return parent
            return None
        if thread_id and pd.get("gmail_thread_id") == thread_id:
            return todo
        desc = todo.description or ""
        if thread_id and (f"thread_id={thread_id}" in desc or f"thread={thread_id}" in desc):
            return todo
        return None

    if thread_id:
        # Prefer Postgres JSON text extract; always rollback on failure so the
        # session is usable (contains() left InFailedSqlTransaction before).
        try:
            from sqlalchemy import cast, String
            hit = (
                db.query(TODO)
                .filter(
                    TODO.organization_id == org_id,
                    TODO.created_by == user_id,
                    cast(TODO.plan_data["gmail_thread_id"], String) == thread_id,
                )
                .order_by(TODO.id.desc())
                .first()
            )
            if hit:
                matched = _match_from_todo(hit)
                if matched:
                    return matched
                if not (hit.title or "").startswith("__GMAIL_DEDUP__"):
                    return hit
        except Exception:
            try:
                db.rollback()
            except Exception:
                pass

        # Reliable scan — small window, no JSON operators
        try:
            candidates = (
                db.query(TODO)
                .filter(
                    TODO.organization_id == org_id,
                    TODO.created_by == user_id,
                )
                .order_by(TODO.id.desc())
                .limit(80)
                .all()
            )
            for todo in candidates:
                matched = _match_from_todo(todo)
                if matched:
                    return matched
        except Exception:
            try:
                db.rollback()
            except Exception:
                pass

        try:
            execs = (
                db.query(Execution)
                .filter(Execution.organization_id == org_id)
                .order_by(Execution.id.desc())
                .limit(40)
                .all()
            )
            for ex in execs:
                state = ex.agent_state if isinstance(ex.agent_state, dict) else {}
                ctx = (state.get("context") or {}).get("workflow_context") or {}
                if ctx.get("gmail_thread_id") == thread_id and ex.todo_id:
                    todo = db.query(TODO).filter(TODO.id == ex.todo_id).first()
                    if todo and todo.created_by == user_id:
                        return todo
        except Exception:
            try:
                db.rollback()
            except Exception:
                pass

    if want_subj:
        try:
            candidates = (
                db.query(TODO)
                .filter(
                    TODO.organization_id == org_id,
                    TODO.created_by == user_id,
                )
                .order_by(TODO.id.desc())
                .limit(40)
                .all()
            )
            for todo in candidates:
                if (todo.title or "").startswith("__GMAIL_DEDUP__"):
                    continue
                desc = todo.description or ""
                pd = _parse_plan_data(todo.plan_data)
                subj_in_desc = ""
                m = re.search(r"Subject:\s*(.+)", desc)
                if m:
                    subj_in_desc = m.group(1).strip()
                cand = _normalize_subject(subj_in_desc or pd.get("subject") or "")
                if cand and cand == want_subj and (
                    "gmail" in (todo.title or "").lower()
                    or pd.get("gmail_thread_id")
                    or "DIGITAL TWIN" in desc
                    or "gmail_push" in desc.lower()
                ):
                    return todo
        except Exception:
            try:
                db.rollback()
            except Exception:
                pass
    return None


def _continue_thread_todo(
    *,
    todo_id: int,
    org_id: int,
    agent_id: int,
    user_id: int,
    msg_id: str,
    meta: dict,
    email_address: str,
    history_id: str,
) -> bool:
    """Append inbound reply into the existing Task Board chat for this Gmail thread."""
    db = SessionLocal()
    try:
        todo = db.query(TODO).filter(TODO.id == todo_id).first()
        if not todo:
            return False

        # Dedup claim for this message so history sync doesn't reprocess (hidden from Task Board)
        dedup = _dedup_title(msg_id)
        if not db.query(TODO).filter(TODO.title.in_([_todo_title(msg_id), dedup])).first():
            marker = TODO(
                organization_id=org_id,
                created_by=user_id,
                title=dedup,
                description=f"Merged into thread todo #{todo.id}",
                status="COMPLETED",
                agent_id=agent_id,
                plan_data={"merged_into_todo_id": todo.id, "gmail_thread_id": meta.get("thread_id")},
            )
            db.add(marker)

        inbound = (
            f"[Inbound email in same thread]\n"
            f"msg_id={msg_id} from={meta.get('sender')}\n"
            f"Subject: {meta.get('subject')}\n"
            f"Snippet: {(meta.get('snippet') or '')[:800]}\n"
            f"Attachments: {meta.get('attachments')}\n"
            f"Continue as digital twin in THIS chat / same Gmail thread_id={meta.get('thread_id')}.\n"
            "If this is criteria/policy or they said handle / take care / proceed / out of N: "
            "save_memory category=work_criteria with fingerprint (topic/title/type) "
            "+ rules/scale, then DO THE WORK for THIS work type — do not re-ask. "
            "Later different topics/documents must get their own fingerprint/memory, not this one."
        )

        exec_obj = (
            db.query(Execution)
            .filter(Execution.todo_id == todo.id, Execution.parent_execution_id == None)  # noqa: E711
            .order_by(Execution.id.desc())
            .first()
        )

        pd = todo.plan_data if isinstance(todo.plan_data, dict) else {}
        if isinstance(todo.plan_data, str):
            try:
                pd = json.loads(todo.plan_data)
            except Exception:
                pd = {}
        pd = dict(pd or {})
        pd["gmail_thread_id"] = meta.get("thread_id")
        pd["last_gmail_message_id"] = msg_id
        todo.plan_data = pd
        flag_modified(todo, "plan_data")

        if exec_obj and exec_obj.status in (
            "WAITING_FOR_REPLY",
            "WAITING_FOR_INTEGRATION",
            "WAITING_FOR_APPROVAL",
            "COMPLETED",
            "FAILED",
        ):
            todo.status = "EXECUTING"
            db.commit()
            exec_id = exec_obj.id
            logger.info(
                "Continuing todo %s for Gmail thread %s (msg %s)",
                todo.id, meta.get("thread_id"), msg_id,
            )
            launch_execution(exec_id, continue_message=inbound)
            return True

            # Already RUNNING — queue inbound on agent_state; do NOT spawn a second execution
        if exec_obj and exec_obj.status in ("RUNNING", "PENDING", "RETRYING"):
            agent_state = dict(exec_obj.agent_state or {})
            meta_as = dict(agent_state.get("metadata") or {})
            queued = meta_as.get("queued_inbounds") or []
            if not isinstance(queued, list):
                queued = []
            queued.append({
                "msg_id": msg_id,
                "thread_id": meta.get("thread_id"),
                "text": inbound,
                "at": time.time(),
            })
            # Cap queue so memory doesn't grow unbounded
            meta_as["queued_inbounds"] = queued[-5:]
            # Also set user_reply so mid-run pickup can see the latest note
            meta_as["user_reply"] = inbound
            agent_state["metadata"] = meta_as
            exec_obj.agent_state = agent_state
            flag_modified(exec_obj, "agent_state")
            db.commit()
            logger.info(
                "Queued inbound msg %s onto RUNNING execution %s (todo %s) — no second spawn",
                msg_id, exec_obj.id, todo.id,
            )
            return True

        # No resumable execution — spawn a fresh one on the same todo
        # PLANNING until the worker flips to EXECUTING (avoids fake "thinking" timer on queue wait)
        todo.status = "PLANNING"
        todo.description = (
            (todo.description or "")
            + f"\n\n---\nFollow-up msg {msg_id}: {meta.get('snippet', '')[:300]}"
        )
        objective = _build_objective(email_address, msg_id, meta, history_id)
        execution = Execution(
            organization_id=org_id,
            todo_id=todo.id,
            agent_id=agent_id,
            status="PENDING",
            agent_state={
                "context": {
                    "workflow_context": _gmail_workflow_context(
                        history_id=history_id,
                        email_address=email_address,
                        msg_id=msg_id,
                        meta=meta,
                        objective=objective,
                        extra_objective=inbound,
                    )
                },
                "metadata": {
                    "gmail_thread_id": meta.get("thread_id"),
                    "thread_id": meta.get("thread_id"),
                    "gmail_message_id": msg_id,
                    "message_id_hdr": meta.get("message_id_hdr"),
                    "inbound_subject": meta.get("subject") or "",
                },
            },
        )
        db.add(execution)
        db.commit()
        db.refresh(execution)
        launch_execution(execution.id)
        return True
    except Exception:
        logger.exception("Failed continuing thread todo")
        db.rollback()
        return False
    finally:
        db.close()


async def _process_one_message(
    *,
    client: httpx.AsyncClient,
    access_token: str,
    msg_id: str,
    org_id: int,
    user_id: int,
    agent_id: int,
    email_address: str,
    history_id: str,
    custom_instructions: str,
    connected_providers: list[str] | None = None,
) -> bool:
    """Triage with cheap metadata first; full MIME only when spawning/continuing."""
    msg_data = await fetch_message(client, access_token, msg_id, format="metadata")
    if not msg_data:
        logger.warning("Could not fetch Gmail message %s", msg_id)
        return False

    meta = extract_message_meta(msg_data)

    # Skip our own outbound mail (twin/user sent) — avoid loops
    sender_l = (meta.get("sender") or "").lower()
    if email_address and email_address.lower() in sender_l:
        logger.info("Skipping outbound/self email %s", msg_id)
        return False

    # Drive/Docs share notifications land IN the inbox after we share a file —
    # not a human ask (From is drive-shares-noreply, not the twin address).
    if is_self_echo(meta.get("sender") or "", meta.get("subject") or "", meta.get("snippet") or ""):
        logger.info("Skipping Drive/Docs self-echo notification %s", msg_id)
        return False

    if meta["internal_date"] > 0 and (time.time() * 1000 - meta["internal_date"]) > 2 * 60 * 60 * 1000:
        logger.info("Skipping stale email %s (>2h old)", msg_id)
        return False

    async def _ensure_full_meta() -> dict:
        """Upgrade to full MIME when we will run the agent (attachments / body)."""
        full = await fetch_message(client, access_token, msg_id, format="full")
        if not full:
            return meta
        return extract_message_meta(full)

    thread_id = meta.get("thread_id")
    db = SessionLocal()
    try:
        existing = _find_todo_by_thread(
            db, user_id, org_id, thread_id, subject=meta.get("subject")
        )
        existing_id = existing.id if existing else None
    finally:
        db.close()

    if existing_id:
        logger.info(
            "Matched Gmail thread %s → todo %s (skip triage, continue)",
            thread_id, existing_id,
        )
        full_meta = await _ensure_full_meta()
        return _continue_thread_todo(
            todo_id=existing_id,
            org_id=org_id,
            agent_id=agent_id,
            user_id=user_id,
            msg_id=msg_id,
            meta=full_meta,
            email_address=email_address,
            history_id=history_id,
        )

    # Replies (e.g. rubric after we asked) must never be dropped by mini triage —
    # even if thread matching failed, spawn/continue rather than IGNORE.
    # Exception: cold promotional blasts must still be blocked.
    is_reply = _is_thread_reply(meta)
    promo = is_promotional(meta.get("sender") or "", meta.get("subject") or "", meta.get("snippet") or "")

    db = SessionLocal()
    try:
        claim = _claim_todo(
            db, org_id, user_id, agent_id, msg_id,
            description=(
                "Claimed promo reject"
                if promo
                else ("Claimed for mini triage" if not is_reply else "Claimed thread reply (bypass triage)")
            ),
        )
        if not claim:
            logger.info("Duplicate Gmail msg %s already claimed. Skipping.", msg_id)
            return False
        todo_id = claim.id
    finally:
        db.close()

    if promo:
        logger.info("Blocked promotional email: '%s' from %s", meta.get("subject"), meta.get("sender"))
        should_process = False
    elif is_reply:
        logger.info(
            "Bypassing mini triage for thread reply '%s' (msg %s)",
            meta.get("subject"), msg_id,
        )
        should_process = True
    else:
        logger.info("Mini triage evaluating: '%s' from %s", meta["subject"], meta["sender"])
        should_process = await should_process_email(
            client,
            meta["sender"],
            meta["subject"],
            meta["snippet"],
            custom_instructions,
            connected_providers=connected_providers,
            user_id=user_id,
        )

    if not should_process:
        reason = (
            "Blocked promotional/marketing email."
            if promo
            else "Rejected by mini triage — not actionable with connected tools."
        )
        logger.info("%s '%s'", reason, meta["subject"])
        db = SessionLocal()
        try:
            todo = db.query(TODO).filter(TODO.id == todo_id).first()
            if todo:
                todo.status = "COMPLETED"
                todo.description = reason
                db.commit()
        finally:
            db.close()
        return False

    # Agent will run — need full MIME for attachments
    meta = await _ensure_full_meta()
    thread_id = meta.get("thread_id") or thread_id

    materials: list[dict] = []
    if meta.get("attachment_parts"):
        try:
            materials = await load_inbound_materials(
                client, access_token, msg_id, meta
            )
        except Exception:
            logger.exception("Failed loading inbound materials for msg %s", msg_id)

    objective = _build_objective(email_address, msg_id, meta, history_id)
    materials_block = format_materials_block(materials)
    if materials_block:
        objective = f"{objective}\n\n{materials_block}"
    if is_reply:
        objective += (
            "\n\nThis is a REPLY in an existing conversation (e.g. criteria/policy/answer "
            "after the twin asked). Use prior thread context; continue the work — do not ignore. "
            "If criteria/handle-it: save_memory work_criteria with fingerprint, then act."
        )

    db = SessionLocal()
    try:
        todo = db.query(TODO).filter(TODO.id == todo_id).first()
        if not todo:
            return False
        todo.description = objective
        # PLANNING until worker starts — EXECUTING here made the UI timer run while still queued
        todo.status = "PLANNING"
        todo.plan_data = {
            "gmail_thread_id": thread_id,
            "gmail_message_id": msg_id,
            "subject": meta.get("subject"),
            "digital_twin": True,
            "email_address": email_address,
            "materials_loaded": len(materials),
        }
        flag_modified(todo, "plan_data")
        db.commit()

        # Seed documents so the model sees attachment text in panel + metadata
        seeded_docs = []
        for m in materials:
            text = (m.get("text") or "").strip()
            if text:
                seeded_docs.append({
                    "title": m.get("filename") or "Inbound attachment",
                    "content_type": "text",
                    "content": text[:20000],
                    "source": "gmail_attachment",
                })

        wf = _gmail_workflow_context(
            history_id=history_id,
            email_address=email_address,
            msg_id=msg_id,
            meta=meta,
            objective=objective,
            user_directives=custom_instructions or None,
        )
        wf["inbound_materials"] = materials

        execution = Execution(
            organization_id=org_id,
            todo_id=todo.id,
            agent_id=agent_id,
            status="PENDING",
            agent_state={
                "context": {"workflow_context": wf},
                "metadata": {
                    "gmail_thread_id": thread_id,
                    "thread_id": thread_id,
                    "gmail_message_id": msg_id,
                    "message_id_hdr": meta.get("message_id_hdr"),
                    "inbound_subject": meta.get("subject") or "",
                    "inbound_materials": materials,
                    "documents": seeded_docs,
                    "materials_read": bool(seeded_docs),
                },
            },
        )
        db.add(execution)
        db.commit()
        db.refresh(execution)
        exec_id = execution.id
    finally:
        db.close()

    logger.info(
        "Spawning Personal Assistant for Gmail msg %s (execution %s)",
        msg_id, exec_id,
    )
    launch_execution(exec_id)
    return True


async def process_google_webhook(email_address: str, history_id: str):
    """
    Handle a Gmail Pub/Sub notification:
    resolve user → honor channel prefs → sync history → triage → launch automations.
    """
    db = SessionLocal()
    try:
        user = db.query(User).filter(
            (User.google_account_email == email_address) |
            (User.email == email_address)
        ).first()
        if not user:
            logger.warning("Webhook for unknown email: %s", email_address)
            return

        user_id = user.id

        membership = db.query(OrganizationMembership).filter(
            OrganizationMembership.user_id == user_id,
            OrganizationMembership.is_active == True,  # noqa: E712
        ).first()
        if not membership:
            logger.warning("User %s has no active organization.", user_id)
            return
        org_id = membership.organization_id

        agent = db.query(AgentDefinition).filter(
            AgentDefinition.user_id == user_id,
            AgentDefinition.name == "Personal Assistant",
        ).first()
        if not agent:
            logger.warning("Personal Assistant missing for user %s", user_id)
            return
        agent_id = agent.id

        # Channel toggle (GoogleWatchChannel.is_active)
        channel = db.query(GoogleWatchChannel).filter(
            GoogleWatchChannel.user_id == user_id,
            GoogleWatchChannel.service_name == "gmail",
        ).first()
        if channel and channel.is_active is False:
            logger.info("Gmail channel disabled for user %s. Skipping.", user_id)
            return

        # Prefs from IntegrationDiscovery
        from plugins.intelligence.discovery import IntegrationDiscovery
        discovery = db.query(IntegrationDiscovery).filter(
            IntegrationDiscovery.user_id == user_id,
            IntegrationDiscovery.provider_name.in_(["google", "google-workspace", "gmail"]),
        ).first()

        gmail_enabled = True
        custom_instructions = ""
        if discovery and discovery.custom_instructions:
            try:
                prefs = json.loads(discovery.custom_instructions)
                gmail_prefs = prefs.get("gmail", {}) if isinstance(prefs, dict) else {}
                gmail_enabled = gmail_prefs.get("enabled", True)
                custom_instructions = gmail_prefs.get("instructions", "") or ""
            except json.JSONDecodeError:
                custom_instructions = discovery.custom_instructions

        if not gmail_enabled:
            logger.info("User %s disabled Gmail automations. Skipping.", user_id)
            return

        start_history_id = (channel.last_history_id if channel else None) or None
        # Capture for update after processing
    finally:
        db.close()

    nango = NangoClient()
    # Avoid force-refresh on every notification — floods hammer Nango under Pub/Sub bursts.
    creds = nango.get_connection("google", str(user_id), force_refresh=False)
    access_token = creds.get("access_token") if creds else None
    if not access_token:
        creds = nango.get_connection("google", str(user_id), force_refresh=True)
        access_token = creds.get("access_token") if creds else None
    if not access_token:
        logger.error("No Google access token for user %s", user_id)
        return

    # Tell mini triage which integrations and granted scopes exist.
    connected_providers: list[str] = []
    try:
        from plugins.executions.workspace_scope import load_capabilities
        caps = load_capabilities(user_id)
        if caps.displays:
            connected_providers = list(caps.displays)
    except Exception as e:
        logger.warning("Could not load connected scopes for triage: %s", e)

    message_ids: list[str] = []
    latest_history_id = str(history_id)
    history_sync_ok = True

    try:
        async with httpx.AsyncClient() as client:
            if start_history_id:
                try:
                    ids, hist, expired = await list_history_message_ids(
                        client, access_token, start_history_id
                    )
                except Exception as e:
                    # Transient network errors already retried in gmail_helpers; keep cursor.
                    logger.error(
                        "Gmail history sync failed for user %s (%s: %s) — cursor NOT advanced",
                        user_id,
                        type(e).__name__,
                        e,
                    )
                    return

                if expired:
                    logger.warning(
                        "HistoryId %s expired for user %s; falling back to recent inbox",
                        start_history_id, user_id,
                    )
                    message_ids = await fetch_recent_inbox_message_ids(client, access_token, max_results=5)
                    latest_history_id = str(history_id)
                elif hist is None:
                    # API error (not empty success) — do not advance cursor or we skip mail forever
                    logger.error(
                        "Gmail history list failed for user %s (start=%s); cursor NOT advanced",
                        user_id, start_history_id,
                    )
                    history_sync_ok = False
                    return
                else:
                    message_ids = ids
                    latest_history_id = hist or str(history_id)
            else:
                message_ids = await fetch_recent_inbox_message_ids(client, access_token, max_results=3)
                latest_history_id = str(history_id)

            if not message_ids:
                logger.info(
                    "No new Gmail messages for %s (history %s → %s)",
                    email_address, start_history_id, latest_history_id,
                )
            else:
                unique_ids = list(dict.fromkeys(message_ids))
                conc = max(1, min(4, int(os.getenv("GMAIL_WEBHOOK_CONCURRENCY", "2"))))
                sem = asyncio.Semaphore(conc)

                async def _run_one(mid: str):
                    async with sem:
                        try:
                            await _process_one_message(
                                client=client,
                                access_token=access_token,
                                msg_id=mid,
                                org_id=org_id,
                                user_id=user_id,
                                agent_id=agent_id,
                                email_address=email_address,
                                history_id=latest_history_id,
                                custom_instructions=custom_instructions,
                                connected_providers=connected_providers,
                            )
                        except Exception as e:
                            logger.exception("Failed processing Gmail msg %s: %s", mid, e)

                await asyncio.gather(*[_run_one(mid) for mid in unique_ids])
    except Exception as e:
        logger.exception(
            "Gmail webhook processing failed for %s: %s — cursor NOT advanced",
            email_address, e,
        )
        return

    if not history_sync_ok:
        return

    # Advance stored history cursor only after a successful sync
    db = SessionLocal()
    try:
        channel = db.query(GoogleWatchChannel).filter(
            GoogleWatchChannel.user_id == user_id,
            GoogleWatchChannel.service_name == "gmail",
        ).first()
        if channel and latest_history_id:
            try:
                if not channel.last_history_id or int(latest_history_id) >= int(channel.last_history_id):
                    channel.last_history_id = latest_history_id
                    flag_modified(channel, "last_history_id")
                    db.commit()
            except ValueError:
                channel.last_history_id = latest_history_id
                db.commit()
        elif not channel:
            # Create a minimal channel row so future history sync works
            channel = GoogleWatchChannel(
                user_id=user_id,
                service_name="gmail",
                channel_id=f"gmail-{user_id}",
                resource_id=f"gmail-{user_id}",
                is_active=True,
                last_history_id=latest_history_id,
            )
            db.add(channel)
            db.commit()
    except Exception as e:
        logger.exception("Failed updating last_history_id: %s", e)
    finally:
        db.close()


@google_webhook_router.post("/google")
async def google_pubsub_webhook(
    payload: PubSubRequest,
    background_tasks: BackgroundTasks,
):
    """Receives Gmail push notifications from Google Cloud Pub/Sub."""
    try:
        decoded_data = base64.b64decode(payload.message.data).decode("utf-8")
        event_data = json.loads(decoded_data)

        email_address = event_data.get("emailAddress")
        history_id = event_data.get("historyId")

        if not email_address or not history_id:
            raise ValueError("Missing emailAddress or historyId in payload")

        logger.info("Received Google Webhook! Email: %s, History ID: %s", email_address, history_id)
        background_tasks.add_task(enqueue_google_webhook, email_address, str(history_id))
        return {"status": "success"}
    except Exception as e:
        logger.error("Failed to decode Google webhook: %s", e)
        raise HTTPException(status_code=400, detail="Invalid payload")
