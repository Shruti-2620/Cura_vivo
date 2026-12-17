from datetime import date

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field
from pymongo.errors import DuplicateKeyError

from app import config
from app.database import db, next_id, now
from app.security import (client_ip, create_access_token, get_current_user, hash_password, rate_limit,
                          verify_password)
from plugins.audit.service import log

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


class Login(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class Register(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    dob: date
    phone: str = Field(default="", max_length=20)


def public(user: dict) -> dict:
    keys = ("name", "email", "role", "patient_id", "specialty", "clinic")
    return {"id": str(user["_id"]), **{k: user.get(k) for k in keys}}


def create_patient(name: str, email: str, password: str, dob: str, phone: str = "", user_id: ObjectId | None = None, **extra) -> dict:
    """Patients get one identity that records, tickets and Curo all share."""
    pid = next_id("CURA")
    user = {"_id": user_id or ObjectId(), "name": name, "email": email.lower(), "password": hash_password(password), "role": "patient",
            "active": True, "patient_id": pid, "created_at": now()}
    try:
        db.users.insert_one(user)
    except DuplicateKeyError:
        raise HTTPException(409, "An account with this email already exists.")
    db.patients.insert_one({
        "_id": pid, "user_id": user["_id"], "name": name, "dob": dob, "phone": phone, "gender": "",
        "blood_group": "", "allergies": "", "conditions": "", "emergency_contact": "", "created_at": now(), **extra,
    })
    return user


@router.post("/login")
def login(body: Login, request: Request):
    email = body.email.lower()
    rate_limit(f"login:{client_ip(request)}:{email}", 8, 60)
    user = db.users.find_one({"email": email})
    if not verify_password(body.password, user and user["password"]):
        if user:
            log({**user, "_ip": client_ip(request)}, "failed sign-in", allowed=False)
        raise HTTPException(401, "Email or password is incorrect.")
    if not user.get("active", True):
        raise HTTPException(403, "This account has been deactivated.")
    token = create_access_token(user)
    log({**user, "_ip": client_ip(request)}, "signed in")
    return {"token": token, "user": public(user)}


@router.post("/register", status_code=201)
def register(body: Register, request: Request):
    rate_limit(f"register:{client_ip(request)}", 10, 60)
    if not date(1900, 1, 1) <= body.dob <= date.today():
        raise HTTPException(422, "Enter a valid date of birth.")
    user = create_patient(body.name.strip(), body.email, body.password, body.dob.isoformat(), body.phone.strip())
    log(user, "created account", patient_id=user["patient_id"])
    return {"token": create_access_token(user), "user": public(user)}


@router.post("/logout", status_code=204)
def logout(user: dict = Depends(get_current_user)):
    log(user, "signed out")


@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    return public(user)


@router.get("/demo")
def demo_accounts():
    """Synthetic accounts for judges. Empty unless DEMO_MODE=true and seed.py has run."""
    if not config.DEMO_MODE:
        return {"accounts": []}
    row = db.meta.find_one({"_id": "demo"}) or {}
    return {"accounts": row.get("accounts", []), "password": row.get("password")}
