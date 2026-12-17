"""Audit trail for every sensitive action: who, when, what, from which sign-in. Entries are only ever added.

Callers log before they return data, so a record is never shown if the log cannot be written."""
from app.database import db, now


def log(user: dict, action: str, *, patient_id: str | None = None, detail: str = "", allowed: bool = True) -> None:
    db.auditlogs.insert_one({
        "at": now(), "user_id": user["_id"], "user_name": user["name"], "role": user["role"],
        "action": action, "patient_id": patient_id, "detail": detail, "allowed": allowed,
        "session": user.get("_session", ""), "ip": user.get("_ip", ""),
    })
