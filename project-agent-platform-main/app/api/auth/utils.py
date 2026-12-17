import re
import logging
import calendar
from datetime import datetime, timedelta
from fastapi import Request

logger = logging.getLogger("app.api.auth.utils")

def validate_phone_number(phone: str) -> bool:
    """
    Validate phone number format (E.164)
    Expected format: +[country code][number]
    Example: +919876543210
    """
    if not phone:
        return False
    # Simple regex for E.164 format
    pattern = r'^\+[1-9]\d{1,14}$'
    return bool(re.match(pattern, phone))

def get_client_ip(request: Request) -> str:
    """Extract client IP address from request"""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0]
    return request.client.host if request.client else "unknown"

def get_next_month_date(base_date: datetime, billing_day: int) -> datetime:
    """
    Calculates the same day in the next month.
    If the day doesn't exist (e.g., Feb 31), it returns the last day of that month.
    """
    if base_date.month == 12:
        next_month = 1
        next_year = base_date.year + 1
    else:
        next_month = base_date.month + 1
        next_year = base_date.year
        
    _, last_day = calendar.monthrange(next_year, next_month)
    target_day = min(billing_day, last_day)
    
    return base_date.replace(year=next_year, month=next_month, day=target_day)
