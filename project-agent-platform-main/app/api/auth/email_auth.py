"""
Email OTP Authentication API
Generic email-based OTP authentication.
Hospital/role-specific logic must be handled by the respective plugin.
"""
from fastapi import APIRouter, Request, Depends, BackgroundTasks
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from app.database.database import get_db
from app.database.models import User, TempFCM, UserProfile
from app.auth.authentication import create_access_token
from app.services.otp_service import OTPService
import logging
import re

logger = logging.getLogger("app.api.auth.email")

email_auth_router = APIRouter(prefix="/auth", tags=["Email Auth API"])


from app.api.auth.utils import validate_phone_number, get_client_ip





@email_auth_router.post("/register-fcm-anonymous")
async def register_fcm_anonymous(request: Request, db: Session = Depends(get_db)):
    """
    Register FCM token before authentication
    This allows sending OTP via FCM to new/unauthenticated users
    
    Body:
        phone_number: str (E.164 format, e.g., +919876543210)
        fcm_token: str
        
    Returns:
        {success: bool, message: str}
    """
    logger.info("POST /auth/register-fcm-anonymous called")
    
    try:
        data = await request.json()
        phone_number = data.get("phone_number")
        fcm_token = data.get("fcm_token")
        
        logger.info(f"📥 Received FCM registration request")
        logger.info(f"   Phone: {phone_number}")
        logger.info(f"   Token: {fcm_token[:50] if fcm_token else 'None'}...")
        
        if not phone_number or not fcm_token:
            logger.error("❌ Missing phone_number or fcm_token")
            return JSONResponse(
                {"success": False, "message": "phone_number and fcm_token required"},
                status_code=400
            )
        
        # Validate phone number
        if not validate_phone_number(phone_number):
            logger.error(f"❌ Invalid phone number format: {phone_number}")
            return JSONResponse(
                {"success": False, "message": "Invalid phone number format. Use E.164 format (e.g., +919876543210)"},
                status_code=400
            )
        
        # SECURITY CRITICAL: Check if user already exists
        # If user exists, we MUST NOT allow anonymous FCM registration
        # This prevents account takeover where an attacker registers their device
        # against a victim's phone number to intercept the OTP.
        existing_user = db.query(User).filter(User.phone_number == phone_number).first()
        if existing_user:
            logger.warning(f"⚠️ Security Alert: Anonymous FCM registration attempted for existing user {phone_number}")
            return JSONResponse(
                {
                    "success": False, 
                    "message": "This number is already registered. For security, OTP will be sent to the registered device/SMS."
                },
                status_code=403
            )
        
        # Register temporary FCM token
        logger.info(f"🔄 Registering FCM token for {phone_number}...")
        success = OTPService.register_temp_fcm(db, phone_number, fcm_token)
        
        if success:
            logger.info(f"✅ FCM token registered anonymously for {phone_number}")
            return JSONResponse({
                "success": True,
                "message": "FCM token registered successfully"
            })
        else:
            logger.error(f"❌ Failed to register FCM token for {phone_number}")
            return JSONResponse(
                {"success": False, "message": "Failed to register FCM token"},
                status_code=500
            )
            
    except Exception as e:
        logger.exception("Error in /register-fcm-anonymous")
        return JSONResponse(
            {"success": False, "message": str(e)},
            status_code=500
        )


@email_auth_router.post("/send-otp")
async def send_otp(request: Request, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    """
    Send OTP via Email.
    Strictly Email-only Authentication.
    """
    logger.info("POST /auth/send-otp called")
    
    try:
        data = await request.json()
        email = data.get("email")
        
        logger.info(f"[OTP_REQUEST] Email: {email}")
        
        if not email or "@" not in email:
             return JSONResponse(
                {"success": False, "message": "Valid email address required"},
                status_code=400
            )

        # Check if user exists by Email
        user = db.query(User).filter(User.email == email).first()
        
        # BLOCK CHECK
        if user and not user.is_active:
            logger.warning(f"OTP blocked: Account {email} is inactive/blocked")
            return JSONResponse(
                {"success": False, "message": "Account is blocked. Please contact support."}, 
                status_code=403
            )



        # Call OTPService with email as identifier AND delivery method (REDIS)
        result = OTPService.create_otp_redis(email=email, background_tasks=background_tasks)
        
        if result["success"]:
            return JSONResponse(result)
        else:
            return JSONResponse(result, status_code=400)
            
    except Exception as e:
        logger.exception("Error in /send-otp")
        return JSONResponse({"success": False, "message": str(e)}, status_code=500)


@email_auth_router.post("/verify-otp")
async def verify_otp(request: Request, db: Session = Depends(get_db)):
    """
    Verify OTP and login/register user (Email Only).
    """
    logger.info("POST /auth/verify-otp called")
    
    try:
        data = await request.json()
        email = data.get("email")
        otp_code = data.get("otp_code")
        
        if not email or not otp_code:
            return JSONResponse(
                {"success": False, "message": "Email and otp_code required"},
                status_code=400
            )

        # 1. Verify OTP using email column (REDIS)
        result = OTPService.verify_otp_redis(email, otp_code)
        
        if not result["success"]:
            return JSONResponse({"success": False, "message": result["message"]}, status_code=401)
        
        # 2. OTP Verified. Find or Create User.
        user = db.query(User).filter(User.email == email).first()
            
        if user and not user.is_active:
             logger.warning(f"Login blocked: Account {email} is inactive")
             return JSONResponse({"status": "error", "message": "Account is blocked. Please contact support."}, status_code=401)

        if not user:
            # Check for Web Client Restriction - Web users must register on mobile app first
            client_platform = request.headers.get("X-Client-Platform")
            if client_platform == "web":
                return JSONResponse(
                    {
                        "success": False, 
                        "message": "New users must register via the MedBro mobile app. Please download the app to create an account."
                    },
                    status_code=403
                )

            # Create NEW User
            logger.info(f"Creating new user for {email}")
            
            new_username = email.split('@')[0]
            new_email = email
            new_phone = None 

            logger.info(f"New User Params - Email: {new_email}, Username: {new_username}")

            # Generate MedBro ID immediately using username
            from app.api.auth.id_generator import generate_handle_id
            new_medbro_id = generate_handle_id(db, username=new_username)
            logger.info(f"Generated MedBro ID for new user: {new_medbro_id}")
            
            user = User(
                username=new_username,
                phone_number=new_phone,
                email=new_email,
                is_active=True,
                medbro_id=new_medbro_id
            )
            
            db.add(user)
            db.flush() # Flush to get user.id
            
            # Create default profile
            profile = UserProfile(user_id=user.id)
            db.add(profile)
            
            db.commit()
            db.refresh(user)
            
        # 🔄 HEALING: Generate or upgrade MedBro IDs on login
        try:
             from app.api.auth.id_generator import ensure_medbro_id
             ensure_medbro_id(db, user)
        except Exception as e:
                logger.error(f"Failed to ensure MedBro ID on email login: {e}")

        # Create Token
        token = create_access_token({
            "id": user.id,
            "email": user.email, # Use email in token claim
            "username": user.username
        })

        return JSONResponse({
            "success": True,
            "access_token": token,
            "token_type": "bearer",
            "user": {
                "id": user.id,
                "medbro_id": user.medbro_id,
                "phone_number": user.phone_number,
                "username": user.username,
                "email": user.email
            }
        })
        
    except Exception as e:
        logger.exception("Error in /verify-otp")
        return JSONResponse({"success": False, "message": str(e)}, status_code=500)


@email_auth_router.post("/resend-otp")
async def resend_otp(request: Request, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    """
    Resend OTP to email
    """
    logger.info("POST /auth/resend-otp called")
    # Just call send-otp internally
    return await send_otp(request, background_tasks, db)


# Secured Endpoints for Settings Actions (Change Password, etc.)
from app.api.auth.auth import get_current_user

@email_auth_router.post("/send-otp-for-action")
async def send_otp_for_action(
    request: Request, 
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Send OTP to the CURRENTLY LOGGED IN user to verify a sensitive action.
    Prioritizes Email delivery if available.
    """
    try:
        data = await request.json()
        action = data.get("action") # e.g. 'change_vault_password'
        
        # Unified Identifier Strategy: Use Email
        identifier = current_user.email
        
        if not identifier:
             return JSONResponse({"success": False, "message": "User has no email linked"}, status_code=400)

        # Prioritize Email for delivery
        delivery_email = current_user.email 
        
        # We use the identifier for OTP generation/storage (REDIS)
        result = OTPService.create_otp_redis(email=delivery_email, background_tasks=background_tasks)
        
        return JSONResponse(result)
    except Exception as e:
        logger.exception("Error in /send-otp-for-action")
        return JSONResponse({"success": False, "message": str(e)}, status_code=500)


@email_auth_router.post("/verify-otp-for-action")
async def verify_otp_for_action(
    request: Request, 
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Verify OTP for a sensitive action.
    """
    try:
        data = await request.json()
        otp = data.get("otp")
        action = data.get("action")
        
        if not otp:
            return JSONResponse({"success": False, "message": "OTP required"}, status_code=400)

        # Verify against the user's primary identifier
        identifier = current_user.email
        
        if not identifier:
            return JSONResponse({"success": False, "message": "User identifier not found"}, status_code=400)

        result = OTPService.verify_otp_redis(identifier, otp)
        
        if result["success"]:
             return JSONResponse({"success": True, "message": "Verified"})
        else:
             return JSONResponse({"success": False, "message": "Invalid OTP"}, status_code=400)
             
    except Exception as e:
        logger.exception("Error in /verify-otp-for-action")
        return JSONResponse({"success": False, "message": str(e)}, status_code=500)
