"""
Launch executions so the API stays free for other users.

Preferred: Redis queue + the in-process worker pool started at API boot.
Fallback: a bounded thread pool if Redis is down, so jobs still run
without spawning an unbounded number of threads.
"""
import asyncio
import logging
import os
from concurrent.futures import ThreadPoolExecutor

from plugins.executions.queue import worker_concurrency

logger = logging.getLogger("app.executions.launcher")

_fallback_pool: ThreadPoolExecutor | None = None


def _use_queue() -> bool:
    return os.getenv("USE_EXECUTION_QUEUE", "true").lower() in ("1", "true", "yes")


def _pool() -> ThreadPoolExecutor:
    global _fallback_pool
    if _fallback_pool is None:
        _fallback_pool = ThreadPoolExecutor(
            max_workers=worker_concurrency(),
            thread_name_prefix="exec-fallback",
        )
    return _fallback_pool


def _run_in_process(execution_id: int, continue_message: str | None = None):
    from app.database.database import SessionLocal
    from plugins.executions.manager import ExecutionManager

    db = SessionLocal()
    try:
        engine = ExecutionManager(db)
        if continue_message is not None:
            asyncio.run(engine.continue_execution(execution_id, continue_message))
        else:
            asyncio.run(engine.execute(execution_id))
    except Exception:
        logger.exception("Fallback execution %s failed", execution_id)
    finally:
        db.close()


def launch_execution(execution_id: int, continue_message: str | None = None) -> str:
    """
    Launch or continue an execution.

    Returns: "queued" | "threaded"
    """
    if _use_queue():
        try:
            from plugins.executions.queue import TaskQueue
            TaskQueue().enqueue_execution(execution_id, continue_message=continue_message)
            logger.info("Execution %s queued", execution_id)
            return "queued"
        except Exception as e:
            logger.warning("Redis enqueue failed for execution %s (%s); using fallback pool", execution_id, e)

    _pool().submit(_run_in_process, execution_id, continue_message)
    logger.info("Execution %s started on fallback pool", execution_id)
    return "threaded"
