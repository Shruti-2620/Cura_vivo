from sqlalchemy import Column,Integer,String,ForeignKey,Time,Date,DateTime,Boolean,Text,JSON,Float
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database.database import Base
from pgvector.sqlalchemy import Vector
from pydantic import BaseModel
class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    username = Column(String, nullable=False)
    phone_number = Column(String, unique=True, nullable=True, index=True)
    email = Column(String, unique=True, nullable=True)
    password = Column(String, nullable=True)
    
    # Auth & Security
    is_active = Column(Boolean, default=True)
    is_verified = Column(Boolean, default=False)
    fcm_token = Column(String, nullable=True)
    passkey_hash = Column(String, nullable=True)
    total_tokens_used = Column(Integer, default=0)
    
    # Roles
    is_admin = Column(Boolean, default=False)
    
    # OAuth
    google_account_email = Column(String, nullable=True, unique=True)
    permanent_google_email = Column(String, nullable=True)
    google_refresh_token = Column(String, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    profile = relationship("UserProfile", uselist=False, back_populates="user", cascade="all, delete-orphan")
    organizations = relationship("OrganizationMembership", back_populates="user", cascade="all, delete-orphan")

class UserProfile(Base):
    """General Personal Information"""
    __tablename__ = "user_profiles"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True)
    
    full_name = Column(String, nullable=True)
    date_of_birth = Column(Date, nullable=True)
    gender = Column(String, nullable=True)
    
    emergency_contact_name = Column(String, nullable=True)
    emergency_contact_phone = Column(String, nullable=True)
    emergency_contact_relation = Column(String, nullable=True)
    
    onboarding_completed = Column(Boolean, default=False)
    profile_data = Column(JSON, default={}) # Dynamic answers

    
    user = relationship("User", back_populates="profile")




class OTP(Base):
    """OTP model for phone verification"""
    __tablename__ = "otps"
    
    id = Column(Integer, primary_key=True, index=True)
    phone_number = Column(String, nullable=True, index=True) # Optional now
    email = Column(String, nullable=True, index=True) # Added for Email Auth
    otp_code = Column(String(6), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    expires_at = Column(DateTime(timezone=True), nullable=False)
    is_used = Column(Boolean, default=False)
    attempts = Column(Integer, default=0)
    ip_address = Column(String, nullable=True)


class TempFCM(Base):
    """Temporary FCM token storage before authentication"""
    __tablename__ = "temp_fcm_tokens"
    
    id = Column(Integer, primary_key=True, index=True)
    phone_number = Column(String, unique=True, nullable=False, index=True)
    fcm_token = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    expires_at = Column(DateTime(timezone=True), nullable=False)  # 1 hour expiry


class AuditLog(Base):
    """Log tracking for Admin/System Actions"""
    __tablename__ = "audit_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=True) # Admin ID or User ID
    username = Column(String, nullable=True) 
    action = Column(String, nullable=False) # e.g. "DROP_TABLE", "SQL_EXECUTE"
    details = Column(Text, nullable=True) # Details of what changed
    ip_address = Column(String, nullable=True)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())

