"""
OTP Service for Phone Number Authentication
Handles OTP generation, validation, and FCM delivery
"""
import secrets
import logging
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session
from app.database.models import OTP, TempFCM, User
from app.database.models import OTP, TempFCM, User
from app.services.fcm_notifications import FCMNotification
from fastapi import BackgroundTasks

logger = logging.getLogger("app.services.otp")

from app.services.redis_service import redis_client # Redis wrapper
import random
import string


def utc_now():
    """Get current UTC time with timezone awareness"""
    return datetime.now(timezone.utc)


class OTPService:
    """Service for managing OTP authentication"""
    
    OTP_LENGTH = 6
    OTP_EXPIRY_MINUTES = 5
    MAX_ATTEMPTS = 3
    RATE_LIMIT_MINUTES = 60  # 1 hour
    MAX_OTP_REQUESTS_PER_HOUR = 100
    MAX_IP_REQUESTS_PER_HOUR = 50 # Strict IP limit
    TEMP_FCM_EXPIRY_HOURS = 1
    
    @staticmethod
    def generate_otp() -> str:
        """Generate a 6-digit OTP"""
        return ''.join([str(secrets.randbelow(10)) for _ in range(OTPService.OTP_LENGTH)])
    
    @staticmethod
    def create_otp(db: Session, phone_number: str, background_tasks: BackgroundTasks, ip_address: str = None, email: str = None) -> dict:
        """
        Create and send OTP to phone number (VIA EMAIL)
        
        Args:
            email: Target email for secure delivery (replaces insecure FCM)
        
        Returns:
            dict: {success: bool, message: str, expires_in: int}
        """
        try:
            # EMAIL ONLY POLICY (Strict)
            if not email:
                 logger.warning(f"OTP creation blocked: No email provided for {phone_number}")
                 return {
                     "success": False,
                     "message": "Email address is required. Please update your profile.",
                     "expires_in": 0
                 }

            # Check rate limiting - count OTPs in last hour
            if email:
                 one_hour_ago = utc_now() - timedelta(minutes=OTPService.RATE_LIMIT_MINUTES)
                 recent_otps = db.query(OTP).filter(
                     OTP.email == email,
                     OTP.created_at >= one_hour_ago
                 ).count()
            else:
                 # Fallback for old phone logic (if any remains)
                 one_hour_ago = utc_now() - timedelta(minutes=OTPService.RATE_LIMIT_MINUTES)
                 recent_otps = db.query(OTP).filter(
                     OTP.phone_number == phone_number,
                     OTP.created_at >= one_hour_ago
                 ).count()
            
            if recent_otps >= OTPService.MAX_OTP_REQUESTS_PER_HOUR:
                logger.warning(f"Rate limit exceeded for {phone_number}")
                return {
                    "success": False,
                    "message": f"Too many OTP requests. Please try again later.",
                    "expires_in": 0
                }
            
            # Check IP rate limiting
            if ip_address:
                # Filter by IP
                recent_ip_otps = db.query(OTP).filter(
                    OTP.ip_address == ip_address,
                    OTP.created_at >= one_hour_ago
                ).count()
                
                if recent_ip_otps >= OTPService.MAX_IP_REQUESTS_PER_HOUR:
                    logger.warning(f"IP Rate limit exceeded for {ip_address}")
                    return {
                        "success": False,
                        "message": "Too many requests from this device. Please try again later.",
                        "expires_in": 0
                    }
            
            # Generate OTP
            otp_code = OTPService.generate_otp()
            expires_at = utc_now() + timedelta(minutes=OTPService.OTP_EXPIRY_MINUTES)
            
            # Save to database
            new_otp = OTP(
                phone_number=phone_number if not email else None, # Keep phone empty if using email auth
                email=email,
                otp_code=otp_code,
                expires_at=expires_at,
                ip_address=ip_address
            )
            db.add(new_otp)
            db.commit()
            
            logger.info(f"OTP created for {phone_number}")
            
            # ==========================================
            # DELIVERY MECHANISM
            # ==========================================
            # AUTH POLICY: Login/Register OTPs must go via EMAIL ONLY.
            # "Other" notifications can use FCM (handled separately).
            # SMS is STRICTLY DISABLED.
            
            delivery_successful = False
            
            # 1. Email (Mandatory for Auth)
            if email:
                from app.services.email_service import EmailService
                # Use BackgroundTasks for non-blocking email delivery
                # This is critical for high-throughput (>100 req/sec)
                background_tasks.add_task(EmailService.send_otp, email, otp_code)
                delivery_successful = True
                logger.info(f"OTP email scheduled for {email}")

            if delivery_successful:
                return {
                    "success": True,
                    "message": f"OTP sent to your email: {email}",
                    "expires_in": OTPService.OTP_EXPIRY_MINUTES * 60
                }
            else:
                logger.warning(f"Delivery failed for {phone_number}. Email: {email}")
                return {
                    "success": False,
                    "message": "Failed to send OTP via Email. Please try again.",
                    "expires_in": 0
                }
                
        except Exception as e:
            logger.error(f"Error creating OTP: {str(e)}")
            db.rollback()
            return {
                "success": False,
                "message": "Failed to send OTP. Please try again.",
                "expires_in": 0
            }
    
    @staticmethod
    def send_otp_via_fcm(db: Session, phone_number: str, otp_code: str) -> bool:
        """
        Send OTP via FCM push notification
        
        Returns:
            bool: True if sent successfully, False otherwise
        """
        try:
            # Get FCM token for this phone number
            # First check user's registered token
            user = db.query(User).filter(User.phone_number == phone_number).first()
            fcm_token = None
            
            if user and user.fcm_token:
                fcm_token = user.fcm_token
                logger.debug(f"Using user's registered FCM token")
            else:
                # Check temporary FCM storage
                temp_fcm = db.query(TempFCM).filter(TempFCM.phone_number == phone_number).first()
                if temp_fcm and temp_fcm.expires_at > utc_now():
                    fcm_token = temp_fcm.fcm_token
                    logger.debug(f"Using temporary FCM token")
            
            if not fcm_token:
                logger.warning(f"No FCM token found for {phone_number}")
                return False
            
            # Send notification
            result = FCMNotification.send_notification(
                fcm_token=fcm_token,
                title='🔐 Your MedBro Verification Code',
                body=f'Your OTP is: {otp_code}',
                data={
                    'otp': otp_code,
                    'action': 'otp_verification',
                    'expires_in': str(OTPService.OTP_EXPIRY_MINUTES * 60)
                }
            )
            
            # Enhanced error logging
            if not result.get('success', False):
                error_type = result.get('error_type', 'UNKNOWN')
                error_msg = result.get('error', 'Unknown error')
                
                logger.error(f"FCM send failed for {phone_number}")
                logger.error(f"  Error Type: {error_type}")
                logger.error(f"  Error Message: {error_msg}")
                
                # Provide specific guidance based on error type
                if error_type == 'ENTITY_NOT_FOUND':
                    logger.error("  ⚠️  ACTION REQUIRED: Check Firebase project configuration")
                    logger.error("     - Ensure backend and frontend use the SAME Firebase project")
                    logger.error("     - Verify google-services.json matches firebase-credentials.json")
                elif error_type == 'PROJECT_MISMATCH':
                    logger.error("  ⚠️  ACTION REQUIRED: FCM token is from a different Firebase project")
                    logger.error("     - Regenerate FCM token after fixing Firebase configuration")
                elif error_type == 'UNREGISTERED_TOKEN':
                    logger.warning("  ℹ️  FCM token is invalid/expired - user may need to reinstall app")
                
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"Error sending OTP via FCM: {str(e)}")
            logger.exception(e)  # Log full traceback for debugging
            return False
    
    @staticmethod
    def verify_otp(db: Session, identifier: str, otp_code: str) -> dict:
        """
        Verify OTP code
        
        Returns:
            dict: {success: bool, message: str, user_id: int (if success)}
        """
        try:
            # Identifier can be email or (legacy) phone
            is_email = "@" in identifier
            
            query = db.query(OTP).filter(
                OTP.is_used == False,
                OTP.expires_at > utc_now()
            )
            
            if is_email:
                query = query.filter(OTP.email == identifier)
            else:
                query = query.filter(OTP.phone_number == identifier)
                
            otp_record = query.order_by(OTP.created_at.desc()).first()
            
            if not otp_record:
                logger.warning(f"No valid OTP found for {identifier}")
                return {
                    "success": False,
                    "message": "OTP expired or not found. Please request a new one."
                }
            
            # Check attempts
            if otp_record.attempts >= OTPService.MAX_ATTEMPTS:
                logger.warning(f"Max attempts exceeded for OTP {otp_record.id}")
                otp_record.is_used = True
                db.commit()
                return {
                    "success": False,
                    "message": "Too many incorrect attempts. Please request a new OTP."
                }
            
            # Verify OTP
            if otp_record.otp_code != otp_code:
                otp_record.attempts += 1
                db.commit()
                logger.warning(f"Invalid OTP attempt for {identifier}")
                return {
                    "success": False,
                    "message": f"Invalid OTP. {OTPService.MAX_ATTEMPTS - otp_record.attempts} attempts remaining."
                }
            
            # OTP is correct! Mark as used
            otp_record.is_used = True
            db.commit()
            
            # NOTE: User creation is handled in /verify-otp endpoint (phone_auth.py)
            # This service only verifies OTP, it does NOT create users.
            # The caller is responsible for user lookup/creation with proper context.
            
            logger.info(f"OTP verified successfully for {identifier}")
            return {
                "success": True,
                "message": "OTP verified successfully"
            }
            
        except Exception as e:
            logger.error(f"Error verifying OTP: {str(e)}")
            db.rollback()
            return {
                "success": False,
                "message": "Verification failed. Please try again."
            }
    
    @staticmethod
    def register_temp_fcm(db: Session, phone_number: str, fcm_token: str) -> bool:
        """
        Register FCM token temporarily before authentication
        
        Returns:
            bool: True if registered successfully
        """
        try:
            expires_at = utc_now() + timedelta(hours=OTPService.TEMP_FCM_EXPIRY_HOURS)
            
            # Check if already exists
            existing = db.query(TempFCM).filter(TempFCM.phone_number == phone_number).first()
            
            if existing:
                # Update existing
                existing.fcm_token = fcm_token
                existing.expires_at = expires_at
            else:
                # Create new
                temp_fcm = TempFCM(
                    phone_number=phone_number,
                    fcm_token=fcm_token,
                    expires_at=expires_at
                )
                db.add(temp_fcm)
            
            db.commit()
            logger.info(f"Temporary FCM token registered for {phone_number}")
            return True
            
        except Exception as e:
            logger.error(f"Error registering temp FCM: {str(e)}")
            db.rollback()
            return False
    
    @staticmethod
    def cleanup_expired(db: Session):
        """Clean up expired OTPs and temp FCM tokens"""
        try:
            now = utc_now()
            
            # Delete expired OTPs
            deleted_otps = db.query(OTP).filter(OTP.expires_at < now).delete()
            
            # Delete expired temp FCM tokens
            deleted_fcm = db.query(TempFCM).filter(TempFCM.expires_at < now).delete()
            
            db.commit()
            logger.info(f"Cleanup: {deleted_otps} OTPs, {deleted_fcm} temp FCM tokens deleted")
            
        except Exception as e:
            logger.error(f"Error during cleanup: {str(e)}")
            db.rollback()

    @staticmethod
    def create_otp_redis(email: str, background_tasks: BackgroundTasks = None) -> dict:
        """
        High-Performance OTP Generation using Redis.
        Key Features:
        - Atomic Rate Limiting (INCR)
        - Fast Writes (SETEX)
        - No DB hits
        """
        redis = redis_client.get_client()
        if not redis:
            return {"success": False, "message": "Redis unavailable. Contact support."}

        # 1. Rate Limiting (Redis Atomic)
        # Key: rate_limit:otp:{email}
        # Expires: 1 hour
        rate_key = f"rate_limit:otp:{email}"
        current_count = redis.incr(rate_key)
        
        if current_count == 1:
            redis.expire(rate_key, 3600) # Set expiry on first request
            
        if current_count > OTPService.MAX_OTP_REQUESTS_PER_HOUR:
            logger.warning(f"Redis Rate limit exceeded for {email}")
            return {
                "success": False,
                "message": f"Too many requests. Please try again in 1 hour.",
                "expires_in": 0
            }

        # 2. Generate OTP
        otp_code = ''.join(random.choices(string.digits, k=6))
        
        # 3. Store in Redis (Key: otp:{email}, Value: code, TTL: 5 mins)
        otp_key = f"otp:{email}"
        redis.setex(otp_key, 300, otp_code) # 300 seconds = 5 mins
        
        # 4. Send Email (Async)
        if background_tasks:
             from app.services.email_service import EmailService
             background_tasks.add_task(EmailService.send_otp, email, otp_code)
             logger.info(f"OTP (Redis) scheduled for {email}")

        return {
            "success": True,
            "message": "OTP sent successfully",
            "expires_in": 300
        }

    @staticmethod
    def verify_otp_redis(email: str, otp_code: str) -> dict:
        """
        High-Performance OTP Verification using Redis.
        """
        redis = redis_client.get_client()
        if not redis:
             return {"success": False, "message": "Redis unavailable"}

        otp_key = f"otp:{email}"
        stored_otp = redis.get(otp_key)
        
        if not stored_otp:
            return {"success": False, "message": "OTP expired or not found"}
            
        if stored_otp != otp_code:
            # Optional: Track failed attempts in Redis to prevent brute-force
            return {"success": False, "message": "Invalid OTP"}
            
        # Success! Delete OTP to prevent reuse
        redis.delete(otp_key)
        
        return {"success": True, "message": "OTP verified successfully"}
