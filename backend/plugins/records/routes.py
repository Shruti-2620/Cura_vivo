"""Digital Health Records: profiles, visits, notes, prescriptions, timeline."""
from datetime import date

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator

from app.database import db, next_id, now, out
from app.security import get_current_user, rate_limit, require
from plugins.audit.service import log
from plugins.records.access import authorize_record, treating_doctors
from plugins.records.codes import create_code, use_code
from plugins.records.consent import TEXT, give_consent, has_consent, withdraw_consent

router = APIRouter(prefix="/api/v1/records", tags=["records"])


class Profile(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    dob: date
    phone: str = Field(default="", max_length=20)
    gender: str = Field(default="", max_length=30)
    blood_group: str = Field(default="", max_length=5)
    allergies: str = Field(default="", max_length=500)
    conditions: str = Field(default="", max_length=500)
    emergency_contact: str = Field(default="", max_length=120)

    @field_validator("dob")
    @classmethod
    def sane_dob(cls, v: date):
        if not date(1900, 1, 1) <= v <= date.today():
            raise ValueError("enter a valid date")
        return v


class Agree(BaseModel):
    consent: bool


class CheckIn(BaseModel):
    patient_id: str = Field(min_length=4, max_length=20)
    code: str = Field(pattern=r"^\d{6}$")
    reason: str = Field(default="Consultation", min_length=2, max_length=160)


class NewVisit(BaseModel):
    reason: str = Field(min_length=2, max_length=160)


class VisitNotes(BaseModel):
    reason: str = Field(min_length=2, max_length=160)
    notes: str = Field(min_length=3, max_length=5000)
    prescription: str = Field(default="", max_length=3000)

    @field_validator("notes", "prescription", "reason", mode="before")
    @classmethod
    def trim(cls, v):
        return v.strip() if isinstance(v, str) else v


class Addendum(BaseModel):
    text: str = Field(min_length=3, max_length=2000)


def record(patient: dict) -> dict:
    visits = list(db.visits.find({"patient_id": patient["_id"]}).sort("date", -1))
    links = [g["guardian_id"] for g in db.guardianships.find({"patient_id": patient["_id"], "status": "active"})]
    guardians = [u["name"] for u in db.users.find({"_id": {"$in": links}}, {"name": 1})]
    shown = {k: v for k, v in patient.items() if k not in ("user_id", "created_by")}
    return out({"patient": {**shown, "has_login": bool(patient["user_id"])}, "visits": visits,
                "doctors": treating_doctors(patient["_id"]), "guardians": guardians})


def open_visit(doctor: dict, patient: dict, reason: str) -> dict:
    visit = {
        "_id": next_id("VST"), "patient_id": patient["_id"], "patient_name": patient["name"],
        "doctor_id": doctor["_id"], "doctor_name": doctor["name"], "specialty": doctor.get("specialty", ""),
        "clinic": doctor.get("clinic", ""), "date": now(), "status": "in_progress", "reason": reason.strip(),
        "notes": "", "prescription": "", "addenda": [],
    }
    db.visits.insert_one(visit)
    log(doctor, "opened visit", patient_id=patient["_id"], detail=visit["_id"])
    return visit


# ---------- Patient, or their guardian ----------

@router.get("/me")
def my_record(user: dict = Depends(require("patient"))):
    return record(authorize_record(user, user["patient_id"]))


@router.put("/patients/{patient_id}/profile")
def update_profile(patient_id: str, body: Profile, user: dict = Depends(require("patient"))):
    patient = authorize_record(user, patient_id)
    data = {k: v.strip() if isinstance(v, str) else v for k, v in body.model_dump().items()}
    data["dob"] = body.dob.isoformat()
    db.patients.update_one({"_id": patient_id}, {"$set": data})
    if patient["user_id"]:
        db.users.update_one({"_id": patient["user_id"]}, {"$set": {"name": data["name"]}})
    log(user, "updated profile", patient_id=patient_id)
    return record(db.patients.find_one({"_id": patient_id}))


@router.post("/patients/{patient_id}/visit-code")
def visit_code(patient_id: str, body: Agree, user: dict = Depends(require("patient"))):
    """The patient agrees first, then gets a one-time code. The doctor who uses the code is the one they consented to."""
    authorize_record(user, patient_id)
    if not body.consent:
        raise HTTPException(422, "Please agree before sharing this record.")
    rate_limit(f"code:{user['_id']}", 10, 60)
    log(user, "agreed to share, created visit code", patient_id=patient_id)
    return create_code(patient_id, "visit", user)


@router.get("/consent-text")
def consent_text():
    return {"text": TEXT}


@router.get("/patients/{patient_id}/consents")
def list_consents(patient_id: str, user: dict = Depends(require("patient"))):
    """Every consent ever given for this record, including withdrawn ones."""
    authorize_record(user, patient_id)
    return out(list(db.consents.find({"patient_id": patient_id}, {"given_by": 0}).sort("given_at", -1).limit(100)))


@router.delete("/patients/{patient_id}/consents/{doctor_id}", status_code=204)
def stop_access(patient_id: str, doctor_id: str, user: dict = Depends(require("patient"))):
    """Takes effect on the doctor's very next request."""
    authorize_record(user, patient_id)
    if not ObjectId.is_valid(doctor_id) or not withdraw_consent(patient_id, ObjectId(doctor_id)):
        raise HTTPException(404, "That doctor does not have access.")
    log(user, "withdrew consent", patient_id=patient_id, detail=doctor_id)


@router.get("/patients/{patient_id}/access-log")
def access_log(patient_id: str, user: dict = Depends(require("patient"))):
    """Who opened, or tried to open, this record."""
    authorize_record(user, patient_id)
    rows = db.auditlogs.find(
        {"patient_id": patient_id, "user_id": {"$ne": user["_id"]}},
        {"at": 1, "user_name": 1, "role": 1, "action": 1, "allowed": 1, "session": 1},
    ).sort("at", -1).limit(50)
    return out(list(rows))


# ---------- Doctor ----------

@router.get("/patients")
def my_patients(q: str = "", user: dict = Depends(require("doctor"))):
    rows = list(db.visits.aggregate([
        {"$match": {"doctor_id": user["_id"]}},
        {"$sort": {"date": -1}},
        {"$group": {"_id": "$patient_id", "last_visit": {"$first": "$date"}, "last_reason": {"$first": "$reason"},
                    "visits": {"$sum": 1}, "open": {"$sum": {"$cond": [{"$eq": ["$status", "in_progress"]}, 1, 0]}}}},
        {"$sort": {"last_visit": -1}},
    ]))
    people = {p["_id"]: p for p in db.patients.find({"_id": {"$in": [r["_id"] for r in rows]}})}
    agreed = {c["patient_id"] for c in db.consents.find({"doctor_id": user["_id"], "status": "active"}, {"patient_id": 1})}
    rows = [{**r, "name": people[r["_id"]]["name"], "dob": people[r["_id"]]["dob"], "consent": r["_id"] in agreed}
            for r in rows if r["_id"] in people]
    needle = q.strip().lower()
    return out([r for r in rows if needle in r["name"].lower() or needle in r["_id"].lower()])


@router.post("/check-in", status_code=201)
def check_in(body: CheckIn, user: dict = Depends(require("doctor"))):
    rate_limit(f"checkin:{user['_id']}", 10, 60)
    pid = body.patient_id.strip().upper()
    given_by = use_code(pid, "visit", body.code)
    if not given_by:
        log(user, "failed check-in", patient_id=pid, allowed=False)
        raise HTTPException(403, "That patient ID and code do not match, or the code has expired.")
    if not has_consent(user["_id"], pid):
        give_consent(pid, user, given_by)
    log(user, "received consent", patient_id=pid, detail=f"from {given_by['name']}")
    return out(open_visit(user, db.patients.find_one({"_id": pid}), body.reason))


@router.get("/patients/{patient_id}")
def get_record(patient_id: str, user: dict = Depends(get_current_user)):
    patient = authorize_record(user, patient_id)
    if user.get("patient_id") != patient_id:
        log(user, "viewed record", patient_id=patient_id)
    return record(patient)


@router.post("/patients/{patient_id}/visits", status_code=201)
def follow_up(patient_id: str, body: NewVisit, user: dict = Depends(require("doctor"))):
    patient = authorize_record(user, patient_id)
    if db.visits.find_one({"patient_id": patient_id, "doctor_id": user["_id"], "status": "in_progress"}):
        raise HTTPException(409, "Finish the open visit before starting another.")
    return out(open_visit(user, patient, body.reason))


def own_visit(visit_id: str, user: dict) -> dict:
    visit = db.visits.find_one({"_id": visit_id})
    # A doctor may always finish their own note, even if consent to read the rest was withdrawn
    if not visit or visit["doctor_id"] != user["_id"]:
        log(user, "tried to edit visit", patient_id=visit and visit["patient_id"], detail=visit_id, allowed=False)
        raise HTTPException(403, "Only the doctor who held this visit can write in it.")
    return visit


@router.put("/visits/{visit_id}")
def complete_visit(visit_id: str, body: VisitNotes, user: dict = Depends(require("doctor"))):
    visit = own_visit(visit_id, user)
    done = db.visits.update_one(
        {"_id": visit_id, "status": "in_progress"},
        {"$set": {**body.model_dump(), "status": "completed", "completed_at": now()}})
    if not done.modified_count:
        raise HTTPException(409, "This visit is already signed. Add an addendum instead.")
    log(user, "signed visit notes", patient_id=visit["patient_id"], detail=visit_id)
    return out(db.visits.find_one({"_id": visit_id}))


@router.post("/visits/{visit_id}/addenda", status_code=201)
def add_addendum(visit_id: str, body: Addendum, user: dict = Depends(require("doctor"))):
    visit = own_visit(visit_id, user)
    if visit["status"] != "completed":
        raise HTTPException(409, "Sign the visit first.")
    db.visits.update_one({"_id": visit_id}, {"$push": {"addenda": {"at": now(), "text": body.text.strip()}}})
    log(user, "added addendum", patient_id=visit["patient_id"], detail=visit_id)
    return out(db.visits.find_one({"_id": visit_id}))
