from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database.database import get_db
from app.database.models import User
from app.api.auth.auth import get_current_user
from typing import List

users_router = APIRouter(prefix="/api/users", tags=["Users"])

@users_router.get("/")
def get_users(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Fetch all users. Requires authentication."""
    # For a real admin dashboard, you might want to check `if not current_user.is_admin:` here.
    # But we'll let any logged-in user view the basic list for this demo.
    
    users = db.query(User).all()
    
    # Return a safe dictionary (exclude passwords)
    return {
        "status": "success",
        "data": [
            {
                "id": u.id,
                "username": u.username,
                "email": u.email,
                "is_active": u.is_active,
                "is_admin": u.is_admin,
                "created_at": u.created_at
            } for u in users
        ]
    }
