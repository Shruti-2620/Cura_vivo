"""
Security Middleware and Utilities
Handles JWT authentication, rate limiting, and security headers
"""
from fastapi import Header, HTTPException, Request, status, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from typing import Optional
from datetime import datetime, timedelta
import logging
import hashlib
import json
from functools import wraps
import os

from app.services.redis_service import redis_client
from app.database.database import get_db

# JWT
from jose import JWTError, jwt
from passlib.context import CryptContext

logger = logging.getLogger("app.security")

# ======================== Configuration ========================

# JWT Configuration
SECRET_KEY = os.getenv("JWT_SECRET_KEY")
if not SECRET_KEY:
    SECRET_KEY = "medbro_jwt_default_insecure_key_change_me"
    logger.warning("⚠️ JWT_SECRET_KEY not found in .env! Using insecure default.")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60  # 1 hour

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Rate limiting configuration
# Rate limiting is now handled via Redis in production. 
# Fallback to local memory only if Redis is unavailable.
_local_login_attempts = {}
_local_api_requests = {}

# ======================== Password Hashing ========================

def hash_password(password: str) -> str:
    """Hash a password using bcrypt"""
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash"""
    return pwd_context.verify(plain_password, hashed_password)

# ======================== JWT Token Management ========================

def create_access_token(data: dict, expires_delta: timedelta = None):
    """
    Create JWT token with expiration
    """
    to_encode = data.copy()
    
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({
        "exp": expire,
        "iat": datetime.utcnow()  # Issued at
    })
    
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def decode_token(token: str) -> dict:
    """
    Decode and validate JWT token
    Raises HTTPException if token is invalid or expired
    """
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        
        # Check expiration (jose library does this automatically, but double-check)
        exp = payload.get("exp")
        if exp and datetime.utcnow() > datetime.fromtimestamp(exp):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token has expired"
            )
        
        return payload
        
    except JWTError as e:
        logger.error(f"JWT decode error: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials"
        )

# ======================== Admin Token Verification ========================

async def verify_admin_token_header(
    authorization: str = Header(None),
    db: Session = Depends(get_db)
):
    """
    Verify admin token from Authorization header
    Format: "Bearer <token>"
    """
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header missing",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    if not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authorization header format. Use: Bearer <token>",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    token = authorization.replace("Bearer ", "")
    
    try:
        # Decode JWT
        payload = decode_token(token)
        
        # Extract user info
        user_id = payload.get("sub")
        role = payload.get("role")
        
        if not user_id or role != "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Admin privileges required"
            )
        
        # Verify user still exists and is still admin (if db provided)
        if db:
            from app.database.models import User
            user = db.query(User).filter(User.id == int(user_id)).first()
            
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="User not found"
                )
            
            if not user.is_admin:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Admin privileges revoked"
                )
            
            if not user.is_active:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Account is inactive"
                )
        
        return int(user_id)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Token verification error: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token validation failed"
        )

# ======================== Rate Limiting ========================

def check_rate_limit(identifier: str, max_attempts: int, window_seconds: int) -> bool:
    """
    Check if rate limit is exceeded
    Returns True if within limit, False if exceeded
    """
    now = datetime.utcnow()
    cutoff = now - timedelta(seconds=window_seconds)
    
    # Clean old attempts
    if identifier not in _local_login_attempts:
        _local_login_attempts[identifier] = []
        
    _local_login_attempts[identifier] = [
        attempt for attempt in _local_login_attempts[identifier]
        if attempt > cutoff
    ]
    
    # Check count
    if len(_local_login_attempts[identifier]) >= max_attempts:
        return False
    
    # Record this attempt
    _local_login_attempts[identifier].append(now)
    return True

def rate_limit_login(ip_address: str):
    """
    Rate limit login attempts: 5 per minute
    """
    if not check_rate_limit(f"login_{ip_address}", max_attempts=5, window_seconds=60):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Please try again in 1 minute."
        )

def rate_limit_api(ip_address: str, endpoint: str):
    """
    Rate limit API requests: 100 per minute per endpoint
    """
    if not check_rate_limit(f"api_{ip_address}_{endpoint}", max_attempts=100, window_seconds=60):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please slow down."
        )

# ======================== HIPAA Audit Logging ========================

class AuditLog:
    """HIPAA-compliant audit logging"""
    
    @staticmethod
    def log_admin_action(
        action: str,
        user_id: int,
        admin_id: int,
        details: dict = None,
        ip_address: str = None,
        user_agent: str = None
    ):
        """
        Log administrator actions for HIPAA compliance
        """
        log_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "action": action,
            "admin_id": admin_id,
            "target_user_id": user_id,
            "ip_address": ip_address,
            "user_agent": user_agent,
            "details": details or {}
        }
        
        # Log to file in structured JSON format
        logger.info(f"AUDIT: {json.dumps(log_entry)}")
        
        # TODO: In production, also store in database for persistent audit trail
        # audit_entry = AuditLogDB(**log_entry)
        # db.add(audit_entry)
        # db.commit()
        
        return log_entry
    
    @staticmethod
    def log_data_access(
        action: str,
        user_id: int,
        data_type: str,
        data_id: int = None,
        details: dict = None,
        ip_address: str = None
    ):
        """
        Log data access events (view, download, modify)
        """
        log_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "action": action,
            "user_id": user_id,
            "data_type": data_type,
            "data_id": data_id,
            "ip_address": ip_address,
            "details": details or {}
        }
        
        logger.info(f"DATA_ACCESS: {json.dumps(log_entry)}")
        return log_entry
    
    @staticmethod
    def log_security_event(
        event_type: str,
        severity: str,
        details: dict = None,
        ip_address: str = None
    ):
        """
        Log security-related events
        """
        log_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "event_type": event_type,
            "severity": severity,  # low, medium, high, critical
            "ip_address": ip_address,
            "details": details or {}
        }
        
        logger.warning(f"SECURITY: {json.dumps(log_entry)}")
        return log_entry

# ======================== Rate Limiting ========================

def rate_limit_login(ip_address: str, limit: int = 5, period: int = 60):
    """
    Limit login attempts per IP address using Redis (or fallback to memory).
    Default: 5 attempts per 60 seconds.
    """
    key = f"rate_limit:login:{ip_address}"
    
    # Try Redis first
    r = redis_client.get_client()
    if r:
        try:
            current = r.get(key)
            if current and int(current) >= limit:
                logger.warning(f"🚫 Rate limit exceeded for IP: {ip_address}")
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many login attempts. Please try again later."
                )
            
            pipe = r.pipeline()
            pipe.incr(key)
            pipe.expire(key, period)
            pipe.execute()
            return
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Redis rate limiting error: {e}")
            # Fallback to local memory below
    
    # Fallback/Local Memory Implementation
    now = datetime.utcnow()
    if ip_address not in _local_login_attempts:
        _local_login_attempts[ip_address] = []
    
    # Filter attempts within period
    _local_login_attempts[ip_address] = [
        t for t in _local_login_attempts[ip_address] 
        if now - t < timedelta(seconds=period)
    ]
    
    if len(_local_login_attempts[ip_address]) >= limit:
        logger.warning(f"🚫 [Local] Rate limit exceeded for IP: {ip_address}")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Please try again later."
        )
    
    _local_login_attempts[ip_address].append(now)

def rate_limit_api(ip_address: str, limit: int = 100, period: int = 60):
    """
    General API rate limiting.
    Default: 100 requests per 60 seconds.
    """
    key = f"rate_limit:api:{ip_address}"
    
    r = redis_client.get_client()
    if r:
        try:
            current = r.get(key)
            if current and int(current) >= limit:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="API rate limit exceeded"
                )
            
            pipe = r.pipeline()
            pipe.incr(key)
            pipe.expire(key, period)
            pipe.execute()
            return
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Redis API rate limiting error: {e}")
    
    # Local fallback
    now = datetime.utcnow()
    if ip_address not in _local_api_requests:
        _local_api_requests[ip_address] = []
    
    _local_api_requests[ip_address] = [
        t for t in _local_api_requests[ip_address] 
        if now - t < timedelta(seconds=period)
    ]
    
    if len(_local_api_requests[ip_address]) >= limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="API rate limit exceeded"
        )
    
    _local_api_requests[ip_address].append(now)

# ======================== Security Headers Middleware ========================

async def add_security_headers(request: Request, call_next):
    """
    Add security headers to all responses
    """
    response = await call_next(request)
    
    # Security headers
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    
    return response

# ======================== Input Validation ========================

def validate_email(email: str) -> bool:
    """Validate email format"""
    import re
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email))

def validate_phone(phone: str) -> bool:
    """Validate Indian phone number"""
    import re
    # Indian phone: 10 digits, optionally starting with +91
    pattern = r'^(\+91)?[6-9]\d{9}$'
    return bool(re.match(pattern, phone.replace(' ', '')))

def sanitize_input(text: str) -> str:
    """Basic input sanitization"""
    if not text:
        return ""
    # Remove null bytes and control characters
    return text.strip().replace('\0', '')

# ======================== Helper Functions ========================

def get_client_ip(request: Request) -> str:
    """Get client IP address from request"""
    # Check for forwarded IP (behind proxy)
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    
    # Check for real IP
    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return real_ip
    
    # Fallback to client host
    return request.client.host if request.client else "unknown"

def get_user_agent(request: Request) -> str:
    """Get user agent from request"""
    return request.headers.get("User-Agent", "unknown")

# ======================== Security Utilities Export ========================

__all__ = [
    "create_access_token",
    "decode_token",
    "verify_admin_token_header",
    "hash_password",
    "verify_password",
    "rate_limit_login",
    "rate_limit_api",
    "AuditLog",
    "add_security_headers",
    "validate_email",
    "validate_phone",
    "sanitize_input",
    "get_client_ip",
    "get_user_agent",
]