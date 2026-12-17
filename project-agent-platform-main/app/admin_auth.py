from sqladmin.authentication import AuthenticationBackend
from starlette.requests import Request
from sqlalchemy.orm import Session
from app.database.database import SessionLocal
from app.database.models import User
from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

class AdminAuth(AuthenticationBackend):
    async def login(self, request: Request) -> bool:
        form = await request.form()
        username, password = form.get("username"), form.get("password")

        with SessionLocal() as db:
            user = db.query(User).filter(User.email == username).first()
            if not user or not user.is_admin or not user.password:
                return False
            
            try:
                if not pwd_context.verify(password, user.password):
                    return False
            except Exception:
                # Catch UnknownHashError or other parsing errors if the DB contains a plain text password
                return False

            # Login successful
            request.session.update({"admin_user": str(user.id)})
            return True

    async def logout(self, request: Request) -> bool:
        request.session.clear()
        return True

    async def authenticate(self, request: Request) -> bool:
        token = request.session.get("admin_user")
        if not token:
            return False

        with SessionLocal() as db:
            user = db.query(User).filter(User.id == int(token)).first()
            if not user or not user.is_admin:
                return False
            
            return True

# Initialize the authentication backend (using the JWT secret key for the session cookie)
import os
from app.auth.authentication import SECRET_KEY
authentication_backend = AdminAuth(secret_key=SECRET_KEY)
