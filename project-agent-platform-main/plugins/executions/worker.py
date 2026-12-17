"""Concurrent execution workers.

Several consumers share one Redis queue so many users can run at once.
Each user is capped (AGENT_USER_CONCURRENCY) so one mailbox cannot take every slot.
"""
import asyncio
import json
import logging
import os
import threading
import time

from plugins.executions.queue import TaskQueue, worker_concurrency

logger = logging.getLogger("app.executions.worker")

_stop = threading.Event()
_threads: list[threading.Thread] = []


def _user_id_for(execution_id: int) -> int | None:
    from app.database.database import SessionLocal
    from plugins.executions.models import Execution

    db = SessionLocal()
    try:
        row = db.query(Execution).filter(Execution.id == execution_id).first()
        if row and row.todo:
            return row.todo.created_by
        return None
    finally:
        db.close()


def _run_job(job: dict):
    from app.database.database import SessionLocal
    from plugins.executions.manager import ExecutionManager
    from plugins.executions.models import Execution
    from sqlalchemy.exc import OperationalError

    execution_id = job.get("execution_id")
    continue_message = job.get("continue_message")
    attempts = 3
    last_err: Exception | None = None
    for attempt in range(attempts):
        db = SessionLocal()
        try:
            engine = ExecutionManager(db)
            if continue_message:
                asyncio.run(engine.continue_execution(execution_id, continue_message))
            else:
                asyncio.run(engine.execute(execution_id))
            return
        except OperationalError as e:
            last_err = e
            logger.warning(
                "DB connection lost on execution %s (attempt %s/%s): %s",
                execution_id,
                attempt + 1,
                attempts,
                e,
            )
            try:
                db.rollback()
            except Exception:
                pass
            # execute() may have already flipped PENDING→RUNNING before the drop.
            # Reset so the next attempt can claim again (this worker owns the slot).
            if not continue_message:
                try:
                    fix = SessionLocal()
                    try:
                        row = fix.query(Execution).filter(Execution.id == execution_id).first()
                        if row and row.status == "RUNNING":
                            row.status = "PENDING"
                            if row.todo and row.todo.status == "EXECUTING":
                                row.todo.status = "PLANNING"
                            fix.commit()
                    finally:
                        fix.close()
                except Exception:
                    logger.exception(
                        "Failed to reset execution %s after DB disconnect", execution_id
                    )
            time.sleep(0.4 * (attempt + 1))
        except ValueError as e:
            # Duplicate start after another worker claimed RUNNING — not a hard failure.
            if "already RUNNING" in str(e) or "invalid state: RUNNING" in str(e):
                logger.info("Execution %s: %s", execution_id, e)
                return
            raise
        finally:
            db.close()
    if last_err:
        raise last_err


def _consumer(index: int, queue: TaskQueue):
    logger.info("Execution worker %s started", index)
    while not _stop.is_set():
        try:
            job = queue.dequeue_execution()
            if not job:
                continue
            execution_id = job.get("execution_id")
            if not execution_id:
                continue

            # Drop jobs that are no longer runnable (healed / superseded)
            try:
                from app.database.database import SessionLocal
                from plugins.executions.models import Execution

                _db = SessionLocal()
                try:
                    row = _db.query(Execution).filter(Execution.id == execution_id).first()
                    if not row:
                        continue
                    if job.get("continue_message"):
                        ok = row.status in (
                            "WAITING_FOR_REPLY",
                            "WAITING_FOR_INTEGRATION",
                            "WAITING_FOR_APPROVAL",
                            "FAILED",
                            "COMPLETED",
                        )
                    else:
                        ok = row.status in ("PENDING", "RETRYING", "PAUSED")
                    if not ok:
                        logger.info(
                            "Skipping queue job execution %s (status=%s)",
                            execution_id,
                            row.status,
                        )
                        continue
                finally:
                    _db.close()
            except Exception:
                logger.exception("Pre-check failed for execution %s — skipping", execution_id)
                continue

            user_id = _user_id_for(execution_id)
            if user_id and not queue.acquire_user_slot(user_id, execution_id):
                # Crashed workers can leave slot members forever (TTL only helps eventually).
                acquired = False
                try:
                    from app.database.database import SessionLocal
                    from plugins.executions.models import Execution

                    db = SessionLocal()
                    try:
                        live = {
                            r.id
                            for r in db.query(Execution.id)
                            .filter(Execution.status == "RUNNING")
                            .all()
                        }
                    finally:
                        db.close()
                    if queue.clear_stale_slots(user_id, live):
                        acquired = queue.acquire_user_slot(user_id, execution_id)
                except Exception:
                    logger.exception("Stale slot heal failed for user %s", user_id)
                if not acquired:
                    queue.requeue(job)
                    time.sleep(0.3)
                    continue

            logger.info("Worker %s running execution %s (user %s)", index, execution_id, user_id)
            try:
                _run_job(job)
            except Exception:
                logger.exception("Execution %s failed", execution_id)
            finally:
                queue.release_user_slot(user_id, execution_id)
        except Exception:
            if _stop.is_set():
                break
            # BRPOP idle timeouts are normal — don't spam ERROR logs.
            import redis as _redis

            err = __import__("sys").exc_info()[1]
            if isinstance(err, (_redis.exceptions.TimeoutError, TimeoutError)):
                continue
            logger.exception("Worker %s loop error", index)
            time.sleep(1)


def start_worker_pool() -> int:
    """Start the shared consumer pool. Safe to call once per process."""
    global _threads
    if _threads:
        return len(_threads)

    count = worker_concurrency()
    queue = TaskQueue()
    if not queue.ping():
        logger.warning("Redis unavailable — execution workers not started")
        return 0

    _stop.clear()
    for i in range(count):
        thread = threading.Thread(
            target=_consumer,
            args=(i + 1, queue),
            name=f"exec-worker-{i + 1}",
            daemon=True,
        )
        thread.start()
        _threads.append(thread)
    logger.info("Started %s execution workers (per-user cap %s)", count, os.getenv("AGENT_USER_CONCURRENCY", "2"))

    # Never block API lifespan on orphan heal (Redis scan / queue rebuild can stall).
    def _boot_heal():
        try:
            from plugins.executions.orphan_heal import heal_orphaned_executions
            stats = heal_orphaned_executions()
            if any(stats.values()):
                logger.info("Boot orphan heal: %s", stats)
        except Exception:
            logger.exception("Orphan PENDING recovery failed")

    threading.Thread(target=_boot_heal, name="orphan-heal-boot", daemon=True).start()
    return count


def recover_orphaned_pending(queue: TaskQueue | None = None) -> int:
    """Backward-compatible wrapper — prefer heal_orphaned_executions()."""
    from plugins.executions.orphan_heal import heal_orphaned_executions
    return int(heal_orphaned_executions().get("requeued") or 0)


def stop_worker_pool():
    _stop.set()


class WorkerService:
    """Standalone entry: `python -m plugins.executions.worker`."""

    def start(self):
        started = start_worker_pool()
        if not started:
            raise SystemExit("Redis is required for the execution worker")
        try:
            while not _stop.is_set():
                time.sleep(1)
        except KeyboardInterrupt:
            stop_worker_pool()


if __name__ == "__main__":
    WorkerService().start()
