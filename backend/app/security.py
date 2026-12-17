"""Password hashing, JWT, rate limiting and role checks (adapted from app/auth/security.py)."""
import secrets
import threading
import time
from datetime import timedelta

import bcrypt
import jwt
from bson import ObjectId
from bson.errors import InvalidId
from fastapi import Depends, Header, HTTPException, Request

from app import config
from app.database import db, now

ALGORITHM = "HS256"
TOKEN_HOURS = 8
ROLES = ("patient", "doctor", "support", "admin")


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


_DUMMY = hash_password("not-a-real-password")


def verify_password(password: str, hashed: str | None) -> bool:
    # Always run bcrypt so timing does not reveal whether the email exists
    try:
        ok = bcrypt.checkpw(password.encode(), (hashed or _DUMMY).encode())
    except ValueError:  # bcrypt rejects passwords over 72 bytes
        return False
    return ok and hashed is not None


def create_access_token(user: dict) -> str:
    """Each sign-in gets its own id, so every logged action can be traced back to one login."""
    user["_session"] = "S-" + secrets.token_hex(4).upper()
    return jwt.encode(
        {"sub": str(user["_id"]), "sid": user["_session"], "iat": now(), "exp": now() + timedelta(hours=TOKEN_HOURS)},
        config.JWT_SECRET_KEY, algorithm=ALGORITHM,
    )


def get_current_user(request: Request, authorization: str = Header(default="")) -> dict:
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(401, "Please sign in.")
    try:
        claims = jwt.decode(token, config.JWT_SECRET_KEY, algorithms=[ALGORITHM])
        user = db.users.find_one({"_id": ObjectId(claims["sub"])})
    except (jwt.PyJWTError, KeyError, InvalidId):
        raise HTTPException(401, "Your session has expired. Please sign in again.")
    # Role and status come from the database, never from the token
    if not user or not user.get("active", True):
        raise HTTPException(401, "This account is not active.")
    user["_session"], user["_ip"] = claims.get("sid", ""), client_ip(request)
    return user


def require(*roles: str):
    def check(user: dict = Depends(get_current_user)) -> dict:
        if user["role"] not in roles:
            raise HTTPException(403, "Your account does not have access to this.")
        return user
    return check


_hits: dict[str, list[float]] = {}
_lock = threading.Lock()


def rate_limit(key: str, limit: int, seconds: int) -> None:
    t = time.monotonic()
    with _lock:
        recent = [x for x in _hits.get(key, []) if t - x < seconds]
        if len(recent) >= limit:
            raise HTTPException(429, "Too many attempts. Please wait a minute and try again.")
        recent.append(t)
        _hits[key] = recent


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"
