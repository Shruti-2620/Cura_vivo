"""
Heal orphaned / duplicate executions so the queue cannot stay stuck forever.

Cases handled:
- PENDING on a todo that is already COMPLETED/FAILED/WAIT_* → cancel PENDING
- Multiple PENDING/RUNNING for the same todo → keep newest, fail the rest
- RUNNING with no update past EXECUTION_STALE_MINUTES → FAIL (zombie worker)
- Redis agent_slots members that are not live RUNNING → drop
- Remaining real PENDING on active todos → re-enqueue if missing from Redis
"""
from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timedelta, timezone

logger = logging.getLogger("app.executions.orphan_heal")

_DONE_TODO = (
    "COMPLETED",
    "FAILED",
    "CANCELLED",
)
# Legitimate pauses — NEVER treat as “todo already done” orphans.
_PAUSED_TODO = (
    "WAITING_FOR_REPLY",
    "WAITING_FOR_INTEGRATION",
    "WAITING_FOR_APPROVAL",
)
_TERMINAL_TODO = _DONE_TODO + _PAUSED_TODO
_ACTIVE_TODO = ("EXECUTING", "PLANNING", "PENDING", "RUNNING")


def _stale_minutes() -> int:
    try:
        return max(2, int(os.getenv("EXECUTION_STALE_MINUTES", "12")))
    except ValueError:
        return 12


def _orphan_minutes() -> int:
    """RUNNING with no streamed progress — fail sooner than full stale window."""
    try:
        return max(1, int(os.getenv("EXECUTION_ORPHAN_MINUTES", "2")))
    except ValueError:
        return 2


def _pending_wait_minutes() -> int:
    """How long a PLANNING todo may sit PENDING before we force re-queue / escalate."""
    try:
        return max(1, int(os.getenv("EXECUTION_PENDING_STALE_MINUTES", "3")))
    except ValueError:
        return 3


def _has_progress(ex) -> bool:
    """True if the run has produced any agent output (not just status=RUNNING)."""
    out = ex.output if isinstance(ex.output, dict) else None
    if out:
        msgs = out.get("messages") or []
        if isinstance(msgs, list) and len(msgs) > 0:
            return True
        if out.get("response") or out.get("documents"):
            return True
    state = ex.agent_state if isinstance(ex.agent_state, dict) else None
    if state:
        meta = state.get("metadata") if isinstance(state.get("metadata"), dict) else {}
        if meta.get("messages"):
            return True
        if state.get("checklist") or state.get("current_step"):
            return True
    return False


def _fail_running(ex, reason: str, stats: dict, key: str = "failed_stale_running") -> None:
    ex.status = "FAILED"
    ex.error_message = ex.error_message or reason
    if ex.todo and ex.todo.status in _ACTIVE_TODO:
        siblings = 0
        # Count checked by caller context via query below when needed — keep local
        try:
            from sqlalchemy.orm import object_session
            sess = object_session(ex)
            if sess is not None:
                from plugins.executions.models import Execution
                siblings = (
                    sess.query(Execution)
                    .filter(
                        Execution.todo_id == ex.todo_id,
                        Execution.id != ex.id,
                        Execution.status.in_(["RUNNING", "PENDING", "RETRYING"]),
                    )
                    .count()
                )
        except Exception:
            siblings = 0
        if siblings == 0:
            ex.todo.status = "FAILED"
    stats[key] = stats.get(key, 0) + 1
    logger.warning("Failed orphaned RUNNING execution %s — %s", ex.id, reason)


def heal_orphaned_executions() -> dict:
    """
    Run a full orphan pass. Safe to call from worker boot, API list, or CLI.
    Returns counts of actions taken.
    """
    from app.database.database import SessionLocal
    from plugins.executions.models import Execution
    from plugins.executions.queue import TaskQueue
    from plugins.todos.models import TODO

    stats = {
        "failed_duplicates": 0,
        "failed_stale_running": 0,
        "failed_no_progress": 0,
        "failed_todo_already_done": 0,
        "synced_to_pause": 0,
        "restored_false_orphan": 0,
        "cancelled_pending_on_done_todo": 0,
        "slots_cleared": 0,
        "requeued": 0,
    }

    db = SessionLocal()
    q: TaskQueue | None = None
    try:
        try:
            q = TaskQueue()
            if not q.ping():
                q = None
        except Exception:
            q = None

        now = datetime.now(timezone.utc)
        stale_cut = now - timedelta(minutes=_stale_minutes())
        orphan_cut = now - timedelta(minutes=_orphan_minutes())
        pending_cut = now - timedelta(minutes=_pending_wait_minutes())

        # --- 0) Undo false orphans: RUNNING was failed because todo was pausing ---
        false_orphans = (
            db.query(Execution)
            .filter(Execution.status == "FAILED")
            .filter(
                Execution.error_message.ilike("%Orphan RUNNING: todo already WAITING_%")
            )
            .all()
        )
        for ex in false_orphans:
            err = ex.error_message or ""
            pause = "WAITING_FOR_APPROVAL"
            for p in _PAUSED_TODO:
                if p in err:
                    pause = p
                    break
            ex.status = pause
            ex.error_message = None
            if ex.todo and ex.todo.status in ("FAILED", "EXECUTING", "PLANNING", *_PAUSED_TODO):
                ex.todo.status = pause
            stats["restored_false_orphan"] += 1
            logger.warning("Restored false orphan execution %s → %s", ex.id, pause)
        if false_orphans:
            db.commit()

        # --- 1) Fail zombie / orphaned RUNNING ---
        running = db.query(Execution).filter(Execution.status == "RUNNING").all()
        for ex in running:
            todo_status = ex.todo.status if ex.todo else None

            # Pause states: sync execution to the todo — do NOT fail (approval/reply in flight)
            if todo_status in _PAUSED_TODO:
                ex.status = todo_status
                stats["synced_to_pause"] += 1
                logger.info(
                    "Synced RUNNING execution %s → %s (todo paused; not an orphan)",
                    ex.id,
                    todo_status,
                )
                continue

            # Todo truly finished but worker never finalized
            if todo_status in _DONE_TODO:
                _fail_running(
                    ex,
                    f"Orphan RUNNING: todo already {todo_status}",
                    stats,
                    "failed_todo_already_done",
                )
                continue

            touched = ex.updated_at or ex.created_at
            if touched is None:
                _fail_running(ex, "Orphan RUNNING: missing timestamps", stats)
                continue
            if touched.tzinfo is None:
                touched = touched.replace(tzinfo=timezone.utc)

            # No model/tool output after orphan window → hung on stream / dead worker
            if not _has_progress(ex) and touched <= orphan_cut:
                _fail_running(
                    ex,
                    f"Orphan RUNNING: no progress after {_orphan_minutes()}m (stuck before first model output)",
                    stats,
                    "failed_no_progress",
                )
                continue

            # Had progress once but no updates for full stale window
            if touched <= stale_cut:
                _fail_running(
                    ex,
                    f"Stale RUNNING healed after {_stale_minutes()}m with no updates",
                    stats,
                )

        db.commit()

        # --- 1b) Same todo cannot have two parent RUNNING — keep newest, fail older ---
        # Child (subagent) rows share todo_id; never treat them as duplicate parents.
        running_by_todo: dict[int, list] = {}
        for ex in (
            db.query(Execution)
            .filter(
                Execution.status == "RUNNING",
                Execution.parent_execution_id.is_(None),
            )
            .all()
        ):
            if ex.todo_id is None:
                continue
            running_by_todo.setdefault(ex.todo_id, []).append(ex)
        for tid, group in running_by_todo.items():
            if len(group) < 2:
                continue
            group.sort(key=lambda e: e.id, reverse=True)
            for ex in group[1:]:
                ex.status = "FAILED"
                ex.error_message = ex.error_message or "Superseded duplicate RUNNING on same todo"
                stats["failed_duplicates"] += 1
                logger.warning("Failed duplicate RUNNING execution %s (todo %s)", ex.id, tid)
        db.commit()

        # --- 2) One live parent run per todo: keep newest RUNNING/PENDING, fail older ---
        active = (
            db.query(Execution)
            .filter(
                Execution.status.in_(["RUNNING", "PENDING", "RETRYING"]),
                Execution.parent_execution_id.is_(None),
            )
            .order_by(Execution.todo_id.asc(), Execution.id.desc())
            .all()
        )
        seen_todo: set[int] = set()
        for ex in active:
            tid = ex.todo_id
            if tid is None:
                continue
            if tid in seen_todo:
                ex.status = "FAILED"
                ex.error_message = ex.error_message or "Superseded by newer execution on same todo"
                stats["failed_duplicates"] += 1
                logger.info("Failed duplicate execution %s (todo %s)", ex.id, tid)
                continue
            seen_todo.add(tid)

        db.commit()

        # --- 3) PENDING on finished todos → cancel (do not clog queue) ---
        dangling = (
            db.query(Execution)
            .join(TODO, TODO.id == Execution.todo_id)
            .filter(
                Execution.status.in_(["PENDING", "RETRYING"]),
                TODO.status.in_(_TERMINAL_TODO),
            )
            .all()
        )
        for ex in dangling:
            ex.status = "FAILED"
            ex.error_message = ex.error_message or f"Cancelled: todo already {ex.todo.status}"
            stats["cancelled_pending_on_done_todo"] += 1

        db.commit()

        # --- 4) Redis slots: only RUNNING may hold a slot ---
        live_ids = {
            r.id
            for r in db.query(Execution.id).filter(Execution.status == "RUNNING").all()
        }
        if q is not None:
            for key in q.client.scan_iter("agent_slots:*"):
                try:
                    uid = int(str(key).split(":")[-1])
                except ValueError:
                    continue
                dropped = q.clear_stale_slots(uid, live_ids)
                stats["slots_cleared"] += dropped

            # Purge queue entries for executions that are no longer runnable
            runnable = {
                r.id
                for r in db.query(Execution.id)
                .filter(
                    Execution.status.in_(["PENDING", "RETRYING"]),
                    Execution.parent_execution_id.is_(None),
                )
                .all()
            }
            # Also allow continue jobs — those use WAITING_* with continue_message;
            # plain id-only payloads for non-PENDING should be dropped.
            raw_items = q.client.lrange(q.queue_name, 0, -1) or []
            keep: list[str] = []
            queued_ids: set[int] = set()
            for raw in raw_items:
                try:
                    payload = json.loads(raw)
                except Exception:
                    continue
                eid = payload.get("execution_id")
                if eid is None:
                    continue
                eid = int(eid)
                if payload.get("continue_message"):
                    keep.append(raw)
                    queued_ids.add(eid)
                    continue
                if eid in runnable and eid not in queued_ids:
                    keep.append(json.dumps({"execution_id": eid}))
                    queued_ids.add(eid)
            # Rebuild queue (deduped)
            pipe = q.client.pipeline()
            pipe.delete(q.queue_name)
            for raw in reversed(keep):  # preserve relative order with later lpush/brpop FIFO
                pipe.rpush(q.queue_name, raw)
            pipe.execute()

            # --- 5) Re-enqueue missing parent PENDING on active todos (oldest first, one per todo) ---
            # Subagent PENDING rows stay parked until delegate — never requeue them as roots.
            rows = (
                db.query(Execution)
                .join(TODO, TODO.id == Execution.todo_id)
                .filter(
                    Execution.status.in_(["PENDING", "RETRYING"]),
                    Execution.parent_execution_id.is_(None),
                    TODO.status.in_(_ACTIVE_TODO),
                )
                .order_by(Execution.id.asc())
                .all()
            )
            enqueued_todos: set[int] = set()
            for row in rows:
                if row.todo_id in enqueued_todos:
                    # Extra parent PENDING same todo — fail it
                    row.status = "FAILED"
                    row.error_message = row.error_message or "Superseded duplicate PENDING"
                    stats["failed_duplicates"] += 1
                    continue
                enqueued_todos.add(row.todo_id)
                if row.id in queued_ids:
                    continue
                # Prefer requeue when waiting too long or always if missing
                created = row.created_at
                if created and created.tzinfo is None:
                    created = created.replace(tzinfo=timezone.utc)
                q.enqueue_execution(row.id)
                queued_ids.add(row.id)
                stats["requeued"] += 1
                if created and created < pending_cut:
                    logger.warning(
                        "Re-queued stale PENDING execution %s (todo %s, age > %sm)",
                        row.id,
                        row.todo_id,
                        _pending_wait_minutes(),
                    )
                else:
                    logger.info("Re-queued PENDING execution %s (todo %s)", row.id, row.todo_id)

            db.commit()

    except Exception:
        logger.exception("orphan heal failed")
        db.rollback()
        raise
    finally:
        db.close()

    if any(stats.values()):
        logger.info("Orphan heal: %s", stats)
    return stats
