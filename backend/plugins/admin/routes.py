from typing import Literal

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from pymongo.errors import DuplicateKeyError

from app.database import db, now, out
from app.security import hash_password, require
from plugins.audit.service import log

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])
admin = require("admin")


class NewStaff(BaseModel):
    """Patients register themselves, so only staff accounts are created here."""
    name: str = Field(min_length=2, max_length=80)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    role: Literal["doctor", "support", "admin"]
    specialty: str = Field(default="", max_length=60)
    clinic: str = Field(default="", max_length=80)


class UserChange(BaseModel):
    active: bool | None = None
    role: Literal["support", "admin"] | None = None


def show(user: dict) -> dict:
    return out({k: user.get(k) for k in ("_id", "name", "email", "role", "active", "specialty", "clinic", "patient_id", "created_at")})


@router.get("/stats")
def stats(user: dict = Depends(require("admin", "support"))):
    sent = db.tickets.aggregate([
        {"$match": {"queue": "support"}}, {"$unwind": "$messages"}, {"$match": {"messages.draft_use": {"$type": "string"}}},
        {"$group": {"_id": "$messages.draft_use", "n": {"$sum": 1}}}])
    data = {
        "drafts": {r["_id"]: r["n"] for r in sent},
        "tickets": {s: db.tickets.count_documents({"queue": "support", "status": s}) for s in ("Open", "Replied", "Resolved")},
        "faqs": db.faqs.count_documents({}),
        "top_faqs": list(db.faqs.find({"used": {"$gt": 0}}, {"question": 1, "used": 1}).sort("used", -1).limit(4)),
    }
    if user["role"] == "admin":
        data["users"] = {r: db.users.count_documents({"role": r, "active": True}) for r in ("patient", "doctor", "support", "admin")}
        data["denied"] = db.auditlogs.count_documents({"allowed": False})
    return out(data)


@router.get("/users")
def list_users(_: dict = Depends(admin)):
    return [show(u) for u in db.users.find().sort([("role", 1), ("name", 1)]).limit(500)]


@router.post("/users", status_code=201)
def create_user(body: NewStaff, user: dict = Depends(admin)):
    row = {**body.model_dump(), "email": body.email.lower(), "password": hash_password(body.password), "active": True, "created_at": now()}
    try:
        db.users.insert_one(row)
    except DuplicateKeyError:
        raise HTTPException(409, "An account with this email already exists.")
    log(user, f"created {body.role} account", detail=body.name)
    return show(row)


@router.patch("/users/{user_id}")
def change_user(user_id: str, body: UserChange, user: dict = Depends(admin)):
    target = db.users.find_one({"_id": ObjectId(user_id)}) if ObjectId.is_valid(user_id) else None
    if not target:
        raise HTTPException(404, "User not found.")
    if target["_id"] == user["_id"]:
        raise HTTPException(409, "You cannot change your own access.")
    change = body.model_dump(exclude_none=True)
    # Turning a patient or doctor into staff would mix medical access with support access
    if "role" in change and target["role"] not in ("support", "admin"):
        raise HTTPException(409, "Only support and admin roles can be switched. Create a new account instead.")
    if change:
        db.users.update_one({"_id": target["_id"]}, {"$set": change})
        log(user, "changed account", detail=f"{target['name']}: " + ", ".join(f"{k}={v}" for k, v in change.items()))
    return show(db.users.find_one({"_id": target["_id"]}))
