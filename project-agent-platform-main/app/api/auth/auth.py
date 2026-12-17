from fastapi import APIRouter,Request,Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials, APIKeyCookie
from typing import Optional
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from app.database.database import get_db
from app.database.models import User
from app.auth.authentication import decode_access_token, create_access_token
from passlib.context import CryptContext
import logging

logger = logging.getLogger("app")
logger.setLevel(logging.INFO)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)
logging.getLogger("httpx").setLevel(logging.WARNING)

auth_router = APIRouter(prefix="/auth",tags=["Auth API"])
security = HTTPBearer(auto_error=False)
cookie_scheme = APIKeyCookie(name="access_token", auto_error=False)

password_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_password(password: str) -> str:
    logger.debug("Hashing password")
    return password_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    logger.debug("Verifying password")
    return password_context.verify(plain_password, hashed_password)


def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    cookie_token: Optional[str] = Depends(cookie_scheme),
    db: Session = Depends(get_db)
) -> User:
    """Dependency to get current authenticated user."""
    try:
        token = None
        if credentials:
            token = credentials.credentials
        elif cookie_token:
            token = cookie_token
            
        if not token:
             raise HTTPException(status_code=401, detail="Not authenticated")

        payload = decode_access_token(token)
        user_id = payload.get("id")
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token")
        
        user = db.query(User).filter(User.id == user_id).first()
        if not user or not user.is_active:
            raise HTTPException(status_code=401, detail="User inactive or not found")
        
        return user
    except Exception as e:
        if isinstance(e, HTTPException): raise e
        logger.error(f"Authentication error: {str(e)}")
        raise HTTPException(status_code=401, detail="Authentication failed")

def get_current_user_optional(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    cookie_token: Optional[str] = Depends(cookie_scheme),
    db: Session = Depends(get_db)
) -> Optional[User]:
    """Optional authentication."""
    try:
        token = None
        if credentials:
            token = credentials.credentials
        elif cookie_token:
            token = cookie_token
            
        if not token:
            return None

        payload = decode_access_token(token)
        user_id = payload.get("id")
        if not user_id:
            return None
        
        return db.query(User).filter(User.id == user_id).first()
    except:
        return None


from app.database.models import User, UserProfile

@auth_router.post("/register")
async def register(request: Request, db: Session = Depends(get_db)):
    logger.info("POST /register called")

    try:
        data = await request.json()
        logger.debug(f"Register data received: {data}")

        username = data.get("username")
        email = data.get("email")
        password = data.get("password")
        phone_number = data.get("phone_number")
        
        if not phone_number or phone_number.strip() == "":
            phone_number = None

        # Validate Phone Number if provided
        if phone_number:
            from app.api.auth.utils import validate_phone_number
            if not validate_phone_number(phone_number):
                 logger.warning(f"Invalid phone number format rejected: {phone_number}")
                 return JSONResponse({"status": "error", "message": "Invalid phone number format"}, status_code=400)

        # Basic validation
        if not (username and email and password):
            logger.error("Missing username/email/password during registration")
            return JSONResponse({"status": "error", "message": "Username, email, and password are required"})

        existing_user = db.query(User).filter(
            (User.email == email) | ((User.phone_number == phone_number) & (User.phone_number != ""))
        ).first()

        if existing_user:
            logger.warning("Registration failed: User/Email/Phone already exists")
            return JSONResponse({"status": "error", "message": "User already exists"})

        hashed_password = hash_password(password)

        new_user = User(
            username=username, 
            email=email, 
            password=hashed_password,
            phone_number=phone_number
        )
        db.add(new_user)
        db.flush() # Generate ID
        
        # Create default UserProfile
        u_profile = UserProfile(user_id=new_user.id)
        db.add(u_profile)

        db.commit()
        db.refresh(new_user)

        logger.info(f"User registered successfully: {email}")
        return JSONResponse({
            "status": "success", 
            "message": "Successfully registered", 
            "email": email
        })

    except Exception as e:
        logger.exception("Error in /register")
        return JSONResponse({"status": "error", "message": str(e)})


# -------------------------
# LOGIN
# -------------------------
@auth_router.post("/login")
async def login(request: Request, db: Session = Depends(get_db)):
    logger.info("POST /login called")

    try:
        data = await request.json()
        logger.debug(f"Login data received: {data}")

        email = data.get("email")
        password = data.get("password")

        existing_user = db.query(User).filter(User.email == email).first()

        if not existing_user:
            logger.warning("Login failed: User not found")
            return JSONResponse({"status": "error", "message": "User not found"})
            
        if not existing_user.is_active:
             logger.warning(f"Login blocked: Account {email} is inactive")
             return JSONResponse({"status": "error", "message": "Account is blocked. Please contact support."})

        verify = verify_password(password, existing_user.password)

        if verify:
            token = create_access_token({
                "username": existing_user.username,
                "id": existing_user.id,
                "email": email
            })
            
            logger.info("Login successful")
            return JSONResponse({
                "status": "success", 
                "token": token,
                "user": {
                    "id": existing_user.id,
                    "username": existing_user.username,
                    "email": existing_user.email,
                    "total_tokens_used": existing_user.total_tokens_used
                }
            })

        logger.warning("Login failed: Incorrect password")
        return JSONResponse({"status": "error", "message": "Incorrect Password"})

    except Exception as e:
        logger.exception("Error in /login")
        return JSONResponse({"status": "error", "message": str(e)})
