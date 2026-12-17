import json
import logging
import os

import redis

logger = logging.getLogger("app.executions.queue")

QUEUE_NAME = "execution_queue"


def worker_concurrency() -> int:
    raw = os.getenv("AGENT_WORKER_CONCURRENCY", "8")
    try:
        return max(1, int(raw))
    except ValueError:
        return 8


def user_concurrency() -> int:
    raw = os.getenv("AGENT_USER_CONCURRENCY", "2")
    try:
        return max(1, int(raw))
    except ValueError:
        return 2


class TaskQueue:
    def __init__(self):
        redis_host = os.getenv("REDIS_HOST", "localhost")
        redis_port = int(os.getenv("REDIS_PORT", "6379"))
        self.client = redis.Redis(
            host=redis_host,
            port=redis_port,
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=10,
        )
        self.queue_name = QUEUE_NAME

    def ping(self) -> bool:
        try:
            return bool(self.client.ping())
        except Exception as e:
            logger.warning("Redis ping failed: %s", e)
            return False

    def enqueue_execution(self, execution_id: int, continue_message: str | None = None):
        payload = {"execution_id": execution_id}
        if continue_message:
            payload["continue_message"] = continue_message
        self.client.lpush(self.queue_name, json.dumps(payload))
        logger.info("Enqueued execution %s", execution_id)

    def requeue(self, job: dict):
        """Put a job at the tail so a busy user does not block everyone else."""
        self.client.rpush(self.queue_name, json.dumps(job))

    def dequeue_execution(self):
        result = self.client.brpop(self.queue_name, timeout=5)
        if not result:
            return None
        _, payload = result
        return json.loads(payload)

    def acquire_user_slot(self, user_id: int, execution_id: int) -> bool:
        """
        Atomically claim a per-user slot (Lua) so concurrent workers cannot
        exceed AGENT_USER_CONCURRENCY via sadd-then-check races.
        """
        limit = user_concurrency()
        key = f"agent_slots:{user_id}"
        member = str(execution_id)
        # Returns 1 if acquired, 0 if at capacity
        script = """
        local key = KEYS[1]
        local member = ARGV[1]
        local limit = tonumber(ARGV[2])
        local ttl = tonumber(ARGV[3])
        if redis.call('SISMEMBER', key, member) == 1 then
            redis.call('EXPIRE', key, ttl)
            return 1
        end
        if redis.call('SCARD', key) >= limit then
            return 0
        end
        redis.call('SADD', key, member)
        redis.call('EXPIRE', key, ttl)
        return 1
        """
        try:
            ok = self.client.eval(script, 1, key, member, limit, 900)
            return bool(ok)
        except Exception as e:
            logger.warning("acquire_user_slot failed (%s); denying slot", e)
            return False

    def release_user_slot(self, user_id: int | None, execution_id: int):
        if not user_id:
            return
        try:
            self.client.srem(f"agent_slots:{user_id}", str(execution_id))
        except Exception as e:
            logger.warning("Failed to release slot for user %s: %s", user_id, e)

    def clear_stale_slots(self, user_id: int, live_execution_ids: set[int]) -> int:
        """Drop slot members that are not currently RUNNING (crashed workers)."""
        key = f"agent_slots:{user_id}"
        try:
            members = self.client.smembers(key) or set()
        except Exception as e:
            logger.warning("clear_stale_slots read failed: %s", e)
            return 0
        removed = 0
        for m in members:
            try:
                eid = int(m)
            except (TypeError, ValueError):
                self.client.srem(key, m)
                removed += 1
                continue
            if eid not in live_execution_ids:
                self.client.srem(key, m)
                removed += 1
        return removed
