"""The one place that decides who may open a medical record."""
from fastapi import HTTPException

from app.database import db
from plugins.audit.service import log

DENIED = "You can only open records of patients who have visited you."


def has_treated(doctor: dict, patient_id: str) -> bool:
    return db.visits.find_one({"patient_id": patient_id, "doctor_id": doctor["_id"]}, {"_id": 1}) is not None


def authorize_record(user: dict, patient_id: str) -> dict:
    """Return the patient if allowed, otherwise audit the attempt and raise 403.

    An unknown patient id gives the same 403, so ids cannot be probed.
    """
    allowed = (user["role"] == "patient" and user.get("patient_id") == patient_id) or (
        user["role"] == "doctor" and has_treated(user, patient_id))
    patient = db.patients.find_one({"_id": patient_id}) if allowed else None
    if not patient:
        log(user, "tried to open record", patient_id=patient_id, allowed=False)
        raise HTTPException(403, DENIED if user["role"] == "doctor" else "You do not have access to this record.")
    return patient


def treating_doctors(patient_id: str) -> list[dict]:
    """Doctors the patient has visited, most recent first."""
    seen: dict = {}
    for v in db.visits.find({"patient_id": patient_id}).sort("date", -1):
        seen.setdefault(str(v["doctor_id"]), {
            "id": str(v["doctor_id"]), "name": v["doctor_name"], "specialty": v.get("specialty", ""), "last_visit": v["date"]})
    active = {str(u["_id"]) for u in db.users.find({"role": "doctor", "active": True}, {"_id": 1})}
    return [d for k, d in seen.items() if k in active]
