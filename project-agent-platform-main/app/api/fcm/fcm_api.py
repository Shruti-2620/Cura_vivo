"""
FCM Token Management API Endpoints

Handles saving and updating FCM tokens for push notifications
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel, ConfigDict
from typing import Optional
import logging

from app.database.database import get_db
from app.database.models import User
from app.api.auth.auth import get_current_user
from app.auth.security import verify_admin_token_header

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/fcm", tags=["FCM Notifications"])


# ======================== Pydantic Models ========================

class BroadcastNotification(BaseModel):
    """Request model for sending broadcast notifications"""
    title: str
    message: str
    target: str = "all"  # all, verified, unverified

class FCMTokenUpdate(BaseModel):
    """Request model for updating FCM token"""
    fcm_token: str
    
    model_config = ConfigDict(
        json_schema_extra = {
            "example": {
                "fcm_token": "dGVzdF90b2tlbl8xMjM0NTY3ODkw..."
            }
        }
    )


class FCMTokenResponse(BaseModel):
    """Response model for FCM token operations"""
    success: bool
    message: str
    fcm_token: Optional[str] = None


# ======================== Health Check ========================

@router.get("/health", status_code=status.HTTP_200_OK)
async def fcm_health_check():
    """
    Health check endpoint to verify FCM service status
    
    Returns:
        Service status including Firebase initialization
    """
    from app.services.fcm_notifications import get_firebase_status
    
    firebase_status = get_firebase_status()
    
    return {
        "service": "FCM Notifications",
        "status": "healthy" if firebase_status["initialized"] else "degraded",
        "firebase": firebase_status,
        "message": "FCM service is operational" if firebase_status["initialized"] 
                  else "FCM service initialized but notifications are disabled"
    }


# ======================== API Endpoints ========================

@router.post("/token", response_model=FCMTokenResponse, status_code=status.HTTP_200_OK)
async def update_fcm_token(
    token_data: FCMTokenUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Save or update the user's FCM token for push notifications
    
    This endpoint should be called:
    - After user logs in
    - When FCM token is refreshed
    - When user's device changes
    
    Args:
        token_data: FCM token data
        current_user: Authenticated user from JWT
        db: Database session
        
    Returns:
        Success status and message
    """
    try:
        # Update user's FCM token
        current_user.fcm_token = token_data.fcm_token
        db.commit()
        db.refresh(current_user)
        
        logger.info(f"✅ FCM token updated for user {current_user.id}")
        
        return FCMTokenResponse(
            success=True,
            message="FCM token updated successfully",
            fcm_token=token_data.fcm_token
        )
        
    except Exception as e:
        db.rollback()
        logger.error(f"❌ Failed to update FCM token: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update FCM token: {str(e)}"
        )


@router.delete("/token", response_model=FCMTokenResponse, status_code=status.HTTP_200_OK)
async def delete_fcm_token(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Delete the user's FCM token (called on logout)
    
    Args:
        current_user: Authenticated user from JWT
        db: Database session
        
    Returns:
        Success status and message
    """
    try:
        # Clear user's FCM token
        current_user.fcm_token = None
        db.commit()
        
        logger.info(f"🗑️ FCM token deleted for user {current_user.id}")
        
        return FCMTokenResponse(
            success=True,
            message="FCM token deleted successfully"
        )
        
    except Exception as e:
        db.rollback()
        logger.error(f"❌ Failed to delete FCM token: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete FCM token: {str(e)}"
        )


@router.get("/token", response_model=FCMTokenResponse, status_code=status.HTTP_200_OK)
async def get_fcm_token(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get the user's current FCM token
    
    Args:
        current_user: Authenticated user from JWT
        db: Database session
        
    Returns:
        User's FCM token if available
    """
    return FCMTokenResponse(
        success=True,
        message="FCM token retrieved successfully",
        fcm_token=current_user.fcm_token
    )


@router.post("/broadcast")
async def broadcast_notification(
    notification: BroadcastNotification,
    db: Session = Depends(get_db),
    _: int = Depends(verify_admin_token_header)
):
    """
    Send broadcast notification to users (Admin only)
    """
    try:
        from app.services.fcm_notifications import FCMNotification, get_firebase_status
        
        # Check if FCM is initialized
        fcm_status = get_firebase_status()
        if not fcm_status.get("initialized"):
            raise HTTPException(
                status_code=500,
                detail=f"FCM not initialized: {fcm_status.get('error', 'Unknown error')}"
            )
        
        # Get target users
        query = db.query(User).filter(User.fcm_token.isnot(None))
        
        if notification.target == "verified":
            query = query.filter(User.is_verified == True)
        elif notification.target == "unverified":
            query = query.filter(User.is_verified == False)
        
        users = query.all()
        
        if not users:
            return {
                "success": True,
                "sent": 0,
                "failed": 0,
                "total": 0,
                "message": "No users with FCM tokens found"
            }
        
        success_count = 0
        fail_count = 0
        errors = []
        
        fcm = FCMNotification()
        
        for user in users:
            try:
                result = fcm.send_notification(
                    token=user.fcm_token,
                    title=notification.title,
                    body=notification.message,
                    data={"type": "broadcast"}
                )
                
                if result.get("success"):
                    success_count += 1
                else:
                    fail_count += 1
                    error_msg = result.get("error", "Unknown error")
                    errors.append(f"User {user.id}: {error_msg}")
            except Exception as e:
                fail_count += 1
                errors.append(f"User {user.id}: {str(e)}")
        
        logger.info(f"✅ Broadcast completed: {success_count} success, {fail_count} failed")
        
        response = {
            "success": True,
            "sent": success_count,
            "failed": fail_count,
            "total": len(users)
        }
        
        if errors and len(errors) <= 10:
            response["errors"] = errors[:10]
        
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Broadcast error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ======================== Helper Functions ========================

def get_user_fcm_token(user_id: int, db: Session) -> Optional[str]:
    """
    Get FCM token for a specific user
    
    Args:
        user_id: User ID
        db: Database session
        
    Returns:
        FCM token if available, None otherwise
    """
    user = db.query(User).filter(User.id == user_id).first()
    return user.fcm_token if user else None


def get_fcm_tokens_for_users(user_ids: list[int], db: Session) -> list[str]:
    """
    Get FCM tokens for multiple users
    
    Args:
        user_ids: List of user IDs
        db: Database session
        
    Returns:
        List of FCM tokens (excludes users without tokens)
    """
    users = db.query(User).filter(User.id.in_(user_ids)).all()
    return [user.fcm_token for user in users if user.fcm_token]
