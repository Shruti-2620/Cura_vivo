from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from app.database.database import get_db
from app.database.models import User
from app.api.auth.auth import get_current_user, get_current_user_optional
from app.services.google_service import google_service
import logging
import json
import base64
import os

logger = logging.getLogger("app.api.auth.google_oauth")

google_oauth_router = APIRouter(prefix="/auth/google", tags=["Google OAuth"])

@google_oauth_router.get("/url")
async def get_google_auth_url(
    post_login_redirect: str = None,
    current_user: User = Depends(get_current_user_optional)
):
    """
    Returns the Google OAuth authorization URL.
    - post_login_redirect: (Optional) URL to redirect the browser to after successful linking.
    """
    try:
        # Encode state as JSON
        state_data = {}
        if post_login_redirect:
            state_data["redirect"] = post_login_redirect
            
        state = None
        if state_data:
            state = base64.urlsafe_b64encode(json.dumps(state_data).encode()).decode()

        url, final_state = google_service.get_auth_url(state=state)
        return {"url": url, "state": final_state}
    except Exception as e:
        logger.error(f"Failed to generate Google auth URL: {e}")
        raise HTTPException(status_code=500, detail="Failed to initiate Google OAuth")

@google_oauth_router.get("/callback")
async def google_oauth_callback(
    code: str,
    state: str = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_optional)
):
    """
    Handles the Google OAuth callback for web-based flows.
    Supports:
    1. LOGIN: If current_user is None, logs in/registers and returns token via redirect.
    2. LINKING: If current_user is present, links the Google account.
    """
    try:
        from google.oauth2 import id_token
        from google.auth.transport import requests as google_requests
        from app.auth.authentication import create_access_token
        from app.api.auth.id_generator import ensure_medbro_id, generate_handle_id

        credentials = google_service.get_credentials_from_code(code)
        
        # Verify ID token to get email
        id_info = id_token.verify_oauth2_token(
            credentials.id_token, 
            google_requests.Request(), 
            google_service.web_client_id,
            clock_skew_in_seconds=60
        )
        
        email = id_info.get('email')
        if not email:
             raise HTTPException(status_code=400, detail="Google account must have an email")

        # Decode state and extract redirect
        target_redirect = None
        
        if state:
            try:
                # Add correct padding for base64
                missing_padding = len(state) % 4
                if missing_padding:
                    state += '=' * (4 - missing_padding)
                
                decoded_state = base64.urlsafe_b64decode(state).decode()
                try:
                    # Try to parse as JSON
                    state_json = json.loads(decoded_state)
                    if isinstance(state_json, dict):
                        target_redirect = state_json.get("redirect")
                    else:
                        # Fallback: if it's not a dict, treat as plain redirect URL
                        target_redirect = decoded_state
                except json.JSONDecodeError:
                    # Fallback: Treat as plain redirect URL for backward compatibility
                    target_redirect = decoded_state
            except Exception as e:
                logger.warning(f"Failed to decode state: {state}. Error: {e}")

        # ✅ Sanitize target_redirect - MUST be an absolute URL to avoid malformed path redirects
        if not target_redirect or not (target_redirect.startswith("http://") or target_redirect.startswith("https://")):
            logger.info(f"Invalid or missing target_redirect: {target_redirect}. Using fallback.")
            target_redirect = os.getenv("WEB_PROJECT_URL", "http://localhost:3000/auth-success")

        # 1. LINKING FLOW
        if current_user:
            current_user.google_refresh_token = credentials.refresh_token
            db.commit()
            logger.info(f"Successfully linked Google account for user {current_user.id}")
            
            if target_redirect:
                return RedirectResponse(url=target_redirect)
            return {"status": "success", "message": "Linked successfully"}

        # 2. LOGIN / REGISTRATION FLOW
        user = db.query(User).filter(User.email == email).first()

        if not user:
            logger.info(f"Creating new user via Google: {email}")
            username = email.split('@')[0]
            medbro_id = generate_handle_id(db, full_name=username)
            
            user = User(
                username=username,
                email=email,
                is_active=True,
                medbro_id=medbro_id,
                google_refresh_token=credentials.refresh_token
            )
            db.add(user)
            db.flush() # Get user ID
            
            # Create default UserProfile
            from app.database.models import UserProfile
            u_profile = UserProfile(user_id=user.id)
            db.add(u_profile)
            
            db.commit()
            db.refresh(user)
        else:
            if credentials.refresh_token:
                user.google_refresh_token = credentials.refresh_token
                db.commit()
            ensure_medbro_id(db, user)

        if not user.is_active:
             raise HTTPException(status_code=403, detail="Account blocked")

        token = create_access_token({
            "id": user.id,
            "email": user.email,
            "username": user.username
        })

        # Generic login success logic
        pass

        # Redirect back to the separate web project with the token
        # If no target_redirect, we use a default web URL or fallback
        if not target_redirect:
            target_redirect = os.getenv("WEB_PROJECT_URL", "http://localhost:3000/auth-success")

        # ✅ SECURITY HARDENING: Use URL fragment (#) instead of query parameter (?)
        # Fragments are not sent to the server in subsequent requests and are safer to handle in JS.
        if '#' in target_redirect:
            final_redirect = f"{target_redirect}&token={token}"
        else:
            final_redirect = f"{target_redirect}#token={token}"

        return RedirectResponse(url=final_redirect)

    except Exception as e:
        logger.error(f"OAuth callback failed: {e}")
        
        # Fallback redirect if target_redirect wasn't set yet
        if 'target_redirect' not in locals() or not target_redirect:
            target_redirect = os.getenv("WEB_PROJECT_URL", "http://localhost:3000/auth-success")
            
        error_msg = base64.urlsafe_b64encode(str(e).encode()).decode()
        if '#' in target_redirect:
            final_redirect = f"{target_redirect}&error={error_msg}"
        else:
            final_redirect = f"{target_redirect}#error={error_msg}"
            
        return RedirectResponse(url=final_redirect)

@google_oauth_router.post("/exchange-code")
async def exchange_google_code(
    payload: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_optional)
):
    """
    Receives a server_auth_code from the mobile app and exchanges it for tokens.
    Can be used for:
    1. LOGIN: If current_user is None, logs in/registers the user.
    2. LINKING: If current_user is present, links the Google account.
    """
    code = payload.get("code")
    if not code:
        raise HTTPException(status_code=400, detail="Missing auth code")

    try:
        from google.oauth2 import id_token
        from google.auth.transport import requests as google_requests
        from app.auth.authentication import create_access_token
        from app.api.auth.id_generator import ensure_medbro_id, generate_handle_id

        credentials = google_service.exchange_server_auth_code(code)
        
        # Verify the ID token to get user info
        id_info = id_token.verify_oauth2_token(
            credentials.id_token, 
            google_requests.Request(), 
            google_service.mobile_client_id,
            clock_skew_in_seconds=60
        )
        
        email = id_info.get('email')
        if not email:
            raise HTTPException(status_code=400, detail="Google account must have an email")

        # 1. LINKING FLOW
        if current_user:
            current_user.google_refresh_token = credentials.refresh_token
            db.commit()
            logger.info(f"Successfully linked Google account (native) for user {current_user.id}")
            return {
                "status": "success", 
                "message": "Google account linked successfully",
                "has_refresh_token": bool(credentials.refresh_token)
            }

        # 2. LOGIN / REGISTRATION FLOW
        user = db.query(User).filter(User.email == email).first()

        if not user:
            # Create NEW User
            logger.info(f"Creating new user via Google Login: {email}")
            username = email.split('@')[0]
            
            # Generate MedBro ID
            medbro_id = generate_handle_id(db, username=username)
            
            user = User(
                username=username,
                email=email,
                is_active=True,
                medbro_id=medbro_id,
                google_refresh_token=credentials.refresh_token
            )
            db.add(user)
            db.commit()
            db.refresh(user)
        else:
            # Update existing user's refresh token if we got a new one
            if credentials.refresh_token:
                user.google_refresh_token = credentials.refresh_token
                db.commit()
            
            # Healing: Ensure MedBro ID exists
            ensure_medbro_id(db, user)

        if not user.is_active:
            raise HTTPException(status_code=403, detail="Account is blocked")

        # Create Token
        token = create_access_token({
            "id": user.id,
            "email": user.email,
            "username": user.username
        })

        # Generic login success logic
        pass

        return {
            "status": "success",
            "access_token": token,
            "token_type": "bearer",
            "user": {
                "id": user.id,
                "medbro_id": user.medbro_id,
                "username": user.username,
                "email": user.email
            }
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Native OAuth exchange failed: {e}")
        raise HTTPException(status_code=400, detail=f"Failed to exchange Google code: {str(e)}")

