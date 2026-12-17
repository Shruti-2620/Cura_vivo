"""
OTP-based Action Verification Endpoints
Used for sensitive operations like changing vault password
"""

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.database.database import get_db
from app.api.auth.auth import get_current_user
from app.services.otp_service import OTPService
import logging

logger = logging.getLogger("app.api.auth.otp_actions")

router = APIRouter(prefix="/phone-auth", tags=["OTP Actions"])


from schemas.auth import (
    OTPActionRequest,
    OTPVerifyActionRequest
)

# ============= API Endpoints =============


@router.post("/send-otp-for-action")
async def send_otp_for_action(
    request: OTPActionRequest,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Send OTP to authenticated user's phone for sensitive actions
    """
    try:
        # Handle both dict and User object
        if hasattr(current_user, 'phone_number'):
            phone_number = current_user.phone_number
        else:
            phone_number = current_user.get("phone_number")
        
        if not phone_number:
            raise HTTPException(status_code=400, detail="Phone number not found")
        
        # Create and send OTP
        result = OTPService.create_otp(db, phone_number, "authenticated_action")
        
        if result["success"]:
            logger.info(f"OTP sent for action '{request.action}' to {phone_number}")
            return JSONResponse({"success": True, "message": "OTP sent successfully"})
        else:
            raise HTTPException(status_code=429, detail=result["message"])
            
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Error sending OTP for action: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/verify-otp-for-action")
async def verify_otp_for_action(
    request: OTPVerifyActionRequest,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Verify OTP for sensitive actions
    """
    try:
        # Handle both dict and User object
        if hasattr(current_user, 'phone_number'):
            phone_number = current_user.phone_number
        else:
            phone_number = current_user.get("phone_number")
        
        if not phone_number:
            raise HTTPException(status_code=400, detail="Phone number not found")
        
        # Verify OTP
        result = OTPService.verify_otp(db, phone_number, request.otp)
        
        if result["success"]:
            logger.info(f"OTP verified for action '{request.action}' for {phone_number}")
            return JSONResponse({"success": True, "message": "OTP verified successfully"})
        else:
            raise HTTPException(status_code=401, detail=result["message"])
            
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Error verifying OTP for action: {e}")
        raise HTTPException(status_code=500, detail=str(e))
