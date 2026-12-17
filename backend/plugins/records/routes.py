"""Digital Health Records: profiles, visits, notes, prescriptions, timeline."""
import hashlib
import hmac
import secrets
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator

from app import config
from app.database import db, next_id, now, out
from app.security import get_current_user, rate_limit, require
from plugins.audit.service import log
from plugins.records.access import authorize_record, has_treated, treating_doctors

router = APIRouter(prefix="/api/v1/records", tags=["records"])
CODE_MINUTES = 15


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


def code_hash(patient_id: str, code: str) -> str:
    return hmac.new(config.JWT_SECRET_KEY.encode(), f"{patient_id}:{code}".encode(), hashlib.sha256).hexdigest()


def record(patient: dict) -> dict:
    visits = list(db.visits.find({"patient_id": patient["_id"]}).sort("date", -1))
    return out({"patient": {k: v for k, v in patient.items() if k != "user_id"}, "visits": visits})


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


# ---------- Patient ----------

@router.get("/me")
def my_record(user: dict = Depends(require("patient"))):
    patient = authorize_record(user, user["patient_id"])
    return {**record(patient), "doctors": out(treating_doctors(patient["_id"]))}


@router.put("/me")
def update_profile(body: Profile, user: dict = Depends(require("patient"))):
    data = {k: v.strip() if isinstance(v, str) else v for k, v in body.model_dump().items()}
    data["dob"] = body.dob.isoformat()
    db.patients.update_one({"_id": user["patient_id"]}, {"$set": data})
    db.users.update_one({"_id": user["_id"]}, {"$set": {"name": data["name"]}})
    log(user, "updated own profile", patient_id=user["patient_id"])
    return out(db.patients.find_one({"_id": user["patient_id"]}, {"user_id": 0}))


@router.post("/me/visit-code")
def create_visit_code(user: dict = Depends(require("patient"))):
    """A one-time code the patient shows at the desk: this is what makes a first visit real."""
    rate_limit(f"code:{user['_id']}", 10, 60)
    code = f"{secrets.randbelow(1_000_000):06d}"
    expires = now() + timedelta(minutes=CODE_MINUTES)
    db.visitcodes.replace_one(
        {"patient_id": user["patient_id"]},
        {"patient_id": user["patient_id"], "hash": code_hash(user["patient_id"], code), "expires_at": expires, "attempts": 0},
        upsert=True)
    log(user, "created visit code", patient_id=user["patient_id"])
    return {"code": code, "patient_id": user["patient_id"], "expires_at": expires.isoformat()}


@router.get("/me/access-log")
def access_log(user: dict = Depends(require("patient"))):
    """Who opened, or tried to open, this patient's record."""
    rows = db.auditlogs.find(
        {"patient_id": user["patient_id"], "user_id": {"$ne": user["_id"]}},
        {"at": 1, "user_name": 1, "role": 1, "action": 1, "allowed": 1},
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
    rows = [{**r, "name": people[r["_id"]]["name"], "dob": people[r["_id"]]["dob"]} for r in rows if r["_id"] in people]
    needle = q.strip().lower()
    return out([r for r in rows if needle in r["name"].lower() or needle in r["_id"].lower()])


@router.post("/check-in", status_code=201)
def check_in(body: CheckIn, user: dict = Depends(require("doctor"))):
    rate_limit(f"checkin:{user['_id']}", 10, 60)
    pid = body.patient_id.strip().upper()
    # Count the attempt first, so parallel guesses cannot beat the limit
    row = db.visitcodes.find_one_and_update(
        {"patient_id": pid, "expires_at": {"$gt": now()}, "attempts": {"$lt": 5}}, {"$inc": {"attempts": 1}})
    valid = row is not None and hmac.compare_digest(row["hash"], code_hash(pid, body.code))
    # Deleting by hash makes the code strictly single-use
    if not valid or db.visitcodes.delete_one({"patient_id": pid, "hash": row["hash"]}).deleted_count != 1:
        log(user, "failed check-in", patient_id=pid, allowed=False)
        raise HTTPException(403, "That patient ID and code do not match, or the code has expired.")
    return out(open_visit(user, db.patients.find_one({"_id": pid}), body.reason))


@router.get("/patients/{patient_id}")
def get_record(patient_id: str, user: dict = Depends(get_current_user)):
    patient = authorize_record(user, patient_id)
    if user["role"] == "doctor":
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
    if not visit or not has_treated(user, visit["patient_id"]) or visit["doctor_id"] != user["_id"]:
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
