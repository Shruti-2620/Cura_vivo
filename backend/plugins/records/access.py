"""The one place that decides who may open a medical record."""
from fastapi import HTTPException

from app.database import db
from plugins.audit.service import log
from plugins.records.consent import has_consent

DENIED = "You can only open records of patients who have visited you and given consent."


def has_treated(doctor: dict, patient_id: str) -> bool:
    """A real visit is needed, and so is consent that has not been withdrawn."""
    if not has_consent(doctor["_id"], patient_id):
        return False
    return db.visits.find_one({"patient_id": patient_id, "doctor_id": doctor["_id"]}, {"_id": 1}) is not None


def is_guardian(user: dict, patient_id: str) -> bool:
    return db.guardianships.find_one({"guardian_id": user["_id"], "patient_id": patient_id, "status": "active"}, {"_id": 1}) is not None


def can_act_for(user: dict, patient_id: str) -> bool:
    """A patient acts for themselves and for family members with an active link."""
    return user["role"] == "patient" and (user["patient_id"] == patient_id or is_guardian(user, patient_id))


def people_for(user: dict) -> list[dict]:
    """The signed-in patient first, then every family member with an active link."""
    links = {g["patient_id"]: g["relationship"] for g in db.guardianships.find({"guardian_id": user["_id"], "status": "active"}).sort("since", 1)}
    rows = {p["_id"]: p for p in db.patients.find({"_id": {"$in": [user["patient_id"], *links]}})}
    me = {**rows[user["patient_id"]], "relationship": "Me"}
    return [me] + [{**rows[pid], "relationship": rel} for pid, rel in links.items() if pid in rows]


def authorize_record(user: dict, patient_id: str) -> dict:
    """Return the patient if allowed, otherwise audit the attempt and raise 403.

    An unknown patient id gives the same 403, so ids cannot be probed.
    """
    allowed = can_act_for(user, patient_id) or (user["role"] == "doctor" and has_treated(user, patient_id))
    patient = db.patients.find_one({"_id": patient_id}) if allowed else None
    if not patient:
        log(user, "tried to open record", patient_id=patient_id, allowed=False)
        raise HTTPException(403, DENIED if user["role"] == "doctor" else "You do not have access to this record.")
    return patient


def treating_doctors(patient_id: str) -> list[dict]:
    """Doctors the patient has visited and still consents to, most recent first."""
    seen: dict = {}
    for v in db.visits.find({"patient_id": patient_id}).sort("date", -1):
        seen.setdefault(str(v["doctor_id"]), {
            "id": str(v["doctor_id"]), "name": v["doctor_name"], "specialty": v.get("specialty", ""), "last_visit": v["date"]})
    active = {str(u["_id"]) for u in db.users.find({"role": "doctor", "active": True}, {"_id": 1})}
    agreed = {str(c["doctor_id"]) for c in db.consents.find({"patient_id": patient_id, "status": "active"}, {"doctor_id": 1})}
    return [d for k, d in seen.items() if k in active and k in agreed]
