from pydantic import BaseModel

class OTPActionRequest(BaseModel):
    action: str  # e.g., "change_vault_password"

class OTPVerifyActionRequest(BaseModel):
    otp: str
    action: str
