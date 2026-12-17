from fastapi import APIRouter, Depends

from app.database import db, out
from app.security import require

router = APIRouter(prefix="/api/v1/audit", tags=["audit"])


@router.get("")
def list_audit(denied: bool = False, limit: int = 100, user: dict = Depends(require("admin"))):
    query = {"allowed": False} if denied else {}
    return out(list(db.auditlogs.find(query).sort("at", -1).limit(max(1, min(limit, 300)))))
