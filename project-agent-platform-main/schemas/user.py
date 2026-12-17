from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List
from datetime import date, datetime

class OnboardingPersonalInfo(BaseModel):
    """Personal information collected during onboarding"""
    full_name: str = Field(..., min_length=2, max_length=100)
    date_of_birth: date
    gender: str = Field(..., pattern="^(male|female|other|prefer_not_to_say)$")
    
    model_config = ConfigDict(
        json_schema_extra = {
            "example": {
                "full_name": "John Doe",
                "date_of_birth": "1990-01-15",
                "gender": "male"
            }
        }
    )

class OnboardingEmergencyContact(BaseModel):
    """Emergency contact information"""
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    emergency_contact_relation: Optional[str] = None
    
    model_config = ConfigDict(
        json_schema_extra = {
            "example": {
                "emergency_contact_name": "Jane Doe",
                "emergency_contact_phone": "+919876543210",
                "emergency_contact_relation": "Spouse"
            }
        }
    )

class CompleteOnboarding(BaseModel):
    """Complete onboarding data"""
    personal_info: OnboardingPersonalInfo
    emergency_contact: Optional[OnboardingEmergencyContact] = None

class AdminCredentials(BaseModel):
    """Admin credentials for admin panel access"""
    email: str = Field(..., pattern=r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")
    password: str = Field(..., min_length=8)

