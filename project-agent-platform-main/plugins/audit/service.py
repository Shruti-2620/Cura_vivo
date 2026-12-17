from sqlalchemy.orm import Session
from app.database.models import AuditLog
from fastapi import Request

class AuditService:
    @staticmethod
    def log_action(db: Session, action: str, details: str, user_id: int = None, request: Request = None):
        ip_address = request.client.host if request else None
        log = AuditLog(
            user_id=user_id,
            action=action,
            details=details,
            ip_address=ip_address
        )
        db.add(log)
        db.commit()
