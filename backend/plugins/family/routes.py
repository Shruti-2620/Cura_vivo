"""Family Health Lobby.

families (the group) -> family_members (who is in it) -> guardianships (who may act for whom).
Being in a group gives no access. Only an active guardianship does, and it starts in one of two ways:
a guardian creates a child's profile and declares guardianship, or the person shares a one-time code.
"""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator

from app.database import db, next_id, now, out
from app.security import rate_limit, require
from plugins.audit.service import log
from plugins.records.access import authorize_record, can_act_for, people_for
from plugins.records.codes import create_code, use_code

router = APIRouter(prefix="/api/v1/family", tags=["family"])
patient_only = require("patient")
Relation = Literal["Son", "Daughter", "Mother", "Father", "Spouse", "Sibling", "Other"]


def age(dob: date) -> int:
    t = date.today()
    return t.year - dob.year - ((t.month, t.day) < (dob.month, dob.day))


class NewDependent(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    dob: date
    relationship: Literal["Son", "Daughter", "Sibling", "Other"]
    gender: str = Field(default="", max_length=30)
    blood_group: str = Field(default="", max_length=5)
    allergies: str = Field(default="", max_length=500)
    declared: bool

    @field_validator("name", mode="before")
    @classmethod
    def trim(cls, v):
        return v.strip() if isinstance(v, str) else v


class Link(BaseModel):
    patient_id: str = Field(min_length=4, max_length=20)
    code: str = Field(pattern=r"^\d{6}$")
    relationship: Relation


def join_family(user: dict, patient_id: str, relationship: str, basis: str) -> None:
    group = db.families.find_one({"owner_id": user["_id"]})
    if not group:
        group = {"_id": next_id("FAM"), "name": f"{user['name'].split()[-1]} family", "owner_id": user["_id"], "created_at": now()}
        db.families.insert_one(group)
        db.family_members.insert_one({"family_id": group["_id"], "patient_id": user["patient_id"], "relationship": "Me", "joined_at": now()})
    db.family_members.update_one({"family_id": group["_id"], "patient_id": patient_id},
                                 {"$set": {"relationship": relationship, "joined_at": now()}}, upsert=True)
    db.guardianships.update_one({"guardian_id": user["_id"], "patient_id": patient_id}, {"$set": {
        "relationship": relationship, "basis": basis, "status": "active", "since": now()}}, upsert=True)


def end_link(guardian_id, patient_id: str) -> None:
    db.guardianships.update_one({"guardian_id": guardian_id, "patient_id": patient_id}, {"$set": {"status": "ended", "ended_at": now()}})
    group = db.families.find_one({"owner_id": guardian_id})
    if group:
        db.family_members.delete_one({"family_id": group["_id"], "patient_id": patient_id})


def create_dependent(user: dict, name: str, dob: date, relationship: str, **details) -> str:
    """A new, empty record. It can never expose an existing one."""
    pid = next_id("CURA")
    db.patients.insert_one({
        "_id": pid, "user_id": None, "name": name, "dob": dob.isoformat(), "phone": "", "gender": "", "blood_group": "",
        "allergies": "", "conditions": "", "emergency_contact": user["name"], "created_at": now(), "created_by": user["_id"], **details})
    join_family(user, pid, relationship, "declared guardian")
    return pid


@router.get("")
def lobby(user: dict = Depends(patient_only)):
    members = []
    for p in people_for(user):
        last = db.visits.find_one({"patient_id": p["_id"]}, sort=[("date", -1)])
        members.append({
            "id": p["_id"], "name": p["name"], "relationship": p["relationship"], "dob": p["dob"], "blood_group": p["blood_group"],
            "allergies": p["allergies"], "has_login": bool(p["user_id"]), "visits": db.visits.count_documents({"patient_id": p["_id"]}),
            "last_visit": last and {"date": last["date"], "doctor": last["doctor_name"], "reason": last["reason"]},
            "open_tickets": db.tickets.count_documents({"patient_id": p["_id"], "status": {"$ne": "Resolved"}})})
    links = list(db.guardianships.find({"patient_id": user["patient_id"], "status": "active"}))
    names = {u["_id"]: u["name"] for u in db.users.find({"_id": {"$in": [g["guardian_id"] for g in links]}}, {"name": 1})}
    return out({"name": f"{user['name'].split()[-1]} family", "members": members,
                "shared_with": [{"id": g["guardian_id"], "name": names.get(g["guardian_id"], ""), "since": g["since"]} for g in links]})


@router.post("/dependents", status_code=201)
def add_dependent(body: NewDependent, user: dict = Depends(patient_only)):
    rate_limit(f"family:{user['_id']}", 10, 60)
    if not body.declared:
        raise HTTPException(422, "Please confirm that you are this child's parent or legal guardian.")
    if not 0 <= age(body.dob) < 18 or body.dob > date.today():
        raise HTTPException(422, "Only children under 18 can be added this way. Adults join with a family code from their own account.")
    pid = create_dependent(user, body.name, body.dob, body.relationship, gender=body.gender,
                           blood_group=body.blood_group, allergies=body.allergies)
    log(user, "added dependent", patient_id=pid, detail=body.relationship)
    return {"id": pid}


@router.post("/code/{patient_id}")
def family_code(patient_id: str, user: dict = Depends(patient_only)):
    """Consent to be linked. Given by the person, or by a guardian for a child who has no login."""
    patient = authorize_record(user, patient_id)
    if patient["user_id"] not in (None, user["_id"]):
        raise HTTPException(403, "Only this person can share their own record.")
    rate_limit(f"code:{user['_id']}", 10, 60)
    log(user, "created family code", patient_id=patient_id)
    return create_code(patient_id, "family", user)


@router.post("/link", status_code=201)
def link_member(body: Link, user: dict = Depends(patient_only)):
    rate_limit(f"link:{user['_id']}", 10, 60)
    pid = body.patient_id.strip().upper()
    if can_act_for(user, pid):
        raise HTTPException(409, "This person is already in your Family Lobby.")
    if not use_code(pid, "family", body.code):
        log(user, "failed family link", patient_id=pid, allowed=False)
        raise HTTPException(403, "That patient ID and code do not match, or the code has expired.")
    join_family(user, pid, body.relationship, "shared code")
    log(user, "linked family member", patient_id=pid, detail=body.relationship)
    return {"id": pid}


@router.delete("/members/{patient_id}", status_code=204)
def remove_member(patient_id: str, user: dict = Depends(patient_only)):
    patient = authorize_record(user, patient_id)
    if patient_id == user["patient_id"]:
        raise HTTPException(409, "You cannot remove yourself.")
    if not patient["user_id"] and db.guardianships.count_documents({"patient_id": patient_id, "status": "active"}) < 2:
        raise HTTPException(409, "You are the only guardian, so removing this child would leave nobody able to open the record.")
    end_link(user["_id"], patient_id)
    log(user, "removed family member", patient_id=patient_id)


@router.delete("/shared/{guardian_id}", status_code=204)
def stop_sharing(guardian_id: str, user: dict = Depends(patient_only)):
    """Anyone with their own login can withdraw consent at any time."""
    links = db.guardianships.find({"patient_id": user["patient_id"], "status": "active"})
    link = next((g for g in links if str(g["guardian_id"]) == guardian_id), None)
    if not link:
        raise HTTPException(404, "That person does not have access.")
    end_link(link["guardian_id"], user["patient_id"])
    log(user, "stopped family access", patient_id=user["patient_id"])
