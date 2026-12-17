"""One-time consent codes. 'visit' opens a record to a doctor, 'family' links a guardian."""
import hashlib
import hmac
import secrets
from datetime import timedelta
from typing import Literal

from app import config
from app.database import db, now

Purpose = Literal["visit", "family"]
MINUTES = 15
MAX_TRIES = 5


def _hash(patient_id: str, purpose: str, code: str) -> str:
    return hmac.new(config.JWT_SECRET_KEY.encode(), f"{purpose}:{patient_id}:{code}".encode(), hashlib.sha256).hexdigest()


def create_code(patient_id: str, purpose: Purpose, user: dict) -> dict:
    """user is the person giving consent; their name is kept with it."""
    code = f"{secrets.randbelow(1_000_000):06d}"
    expires = now() + timedelta(minutes=MINUTES)
    key = {"patient_id": patient_id, "purpose": purpose}
    db.codes.replace_one(key, {**key, "hash": _hash(patient_id, purpose, code), "expires_at": expires, "attempts": 0,
                              "given_by": {"id": user["_id"], "name": user["name"]}}, upsert=True)
    return {"code": code, "patient_id": patient_id, "expires_at": expires.isoformat()}


def use_code(patient_id: str, purpose: Purpose, code: str) -> dict | None:
    """Who gave the code, once, for the right code; otherwise None. The attempt is counted first, so parallel guesses cannot beat the limit."""
    key = {"patient_id": patient_id, "purpose": purpose}
    row = db.codes.find_one_and_update(
        {**key, "expires_at": {"$gt": now()}, "attempts": {"$lt": MAX_TRIES}}, {"$inc": {"attempts": 1}})
    if not row or not hmac.compare_digest(row["hash"], _hash(patient_id, purpose, code)):
        return None
    return row["given_by"] if db.codes.delete_one({**key, "hash": row["hash"]}).deleted_count == 1 else None
