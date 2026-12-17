"""Timezone-aware helpers for CronJob next_run computation."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import croniter


def resolve_timezone(tz_name: str | None) -> ZoneInfo:
    try:
        return ZoneInfo(tz_name or "UTC")
    except Exception:
        return ZoneInfo("UTC")


def compute_next_run(cron_expression: str, user_timezone: str | None = "UTC", after: datetime | None = None) -> datetime:
    """
    Evaluate a 5-part cron expression in the user's local timezone and return
    the next fire time as an aware UTC datetime (for consistent DB comparisons).
    """
    tz = resolve_timezone(user_timezone)
    base = after or datetime.now(timezone.utc)
    if base.tzinfo is None:
        base = base.replace(tzinfo=timezone.utc)
    local_base = base.astimezone(tz)

    cron = croniter.croniter(cron_expression, local_base)
    next_local = cron.get_next(datetime)
    if next_local.tzinfo is None:
        next_local = next_local.replace(tzinfo=tz)
    return next_local.astimezone(timezone.utc)
