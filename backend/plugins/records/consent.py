"""Patient consent: recorded before a doctor's first read, checked on every read, and withdrawable at any time."""
from app.database import db, now

# Saved with each consent, so it is always clear what the patient agreed to
TEXT = ("I agree that the doctor I give this code to can read this health record, including past visits and prescriptions, "
        "and write in it. I can stop this at any time.")


def has_consent(doctor_id, patient_id: str) -> bool:
    return db.consents.find_one({"doctor_id": doctor_id, "patient_id": patient_id, "status": "active"}, {"_id": 1}) is not None


def give_consent(patient_id: str, doctor: dict, given_by: dict, at=None) -> None:
    """given_by is the person who pressed agree: the patient, or a guardian."""
    db.consents.insert_one({
        "patient_id": patient_id, "doctor_id": doctor["_id"], "doctor_name": doctor["name"], "specialty": doctor.get("specialty", ""),
        "given_by": given_by["id"], "given_by_name": given_by["name"], "method": "one-time visit code", "text": TEXT,
        "status": "active", "given_at": at or now(), "withdrawn_at": None})


def withdraw_consent(patient_id: str, doctor_id) -> bool:
    return db.consents.update_many(
        {"patient_id": patient_id, "doctor_id": doctor_id, "status": "active"},
        {"$set": {"status": "withdrawn", "withdrawn_at": now()}}).modified_count > 0
