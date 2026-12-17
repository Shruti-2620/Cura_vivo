"""Audit trail for every sensitive action. Patients can read the part that concerns them."""
from app.database import db, now


def log(user: dict, action: str, *, patient_id: str | None = None, detail: str = "", allowed: bool = True) -> None:
    db.auditlogs.insert_one({
        "at": now(), "user_id": user["_id"], "user_name": user["name"], "role": user["role"],
        "action": action, "patient_id": patient_id, "detail": detail, "allowed": allowed,
    })
