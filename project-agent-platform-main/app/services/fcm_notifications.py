"""
Firebase Cloud Messaging (FCM) Notification Sender for MedBro Backend

This module provides functions to send push notifications to Flutter app users via FCM.

Setup:
1. Download your Firebase service account JSON from Firebase Console
2. Place it in your backend directory as 'firebase-credentials.json'
3. Install required package: pip install firebase-admin

Usage:
    from app.services.fcm_notifications import send_notification, send_to_multiple_users
    
    # Send to single user
    send_notification(
        fcm_token="user_device_token",
        title="Document Share Request",
        body="Dr. Smith wants to access your Medical Records",
        data={"action": "sharing_request", "request_id": "123"}
    )
"""

try:
    import firebase_admin
    from firebase_admin import credentials, messaging
except ImportError:
    firebase_admin = None
    credentials = None
    messaging = None

from typing import List, Dict, Optional
import logging
import os
import json

logger = logging.getLogger(__name__)

# Initialize Firebase Admin SDK
# Initialize Firebase Admin SDK
_firebase_initialized = False
_firebase_init_method = None
_firebase_init_error = None

def initialize_firebase():
    """
    Initialize Firebase with credentials from environment variables or JSON file.
    
    Priority:
    1. Environment variables (FIREBASE_CREDENTIALS or individual vars)
    2. JSON file (firebase-credentials.json)
    """
    global _firebase_initialized, _firebase_init_method, _firebase_init_error
    
    if firebase_admin is None:
        logger.warning("⚠️ firebase_admin not installed. FCM notifications will be disabled.")
        _firebase_init_error = "firebase_admin module not found"
        return False

    try:
        # Method 1: Try to get credentials from single env variable (JSON string)
        firebase_creds_json = os.getenv('FIREBASE_CREDENTIALS')
        
        if firebase_creds_json:
            logger.info("� Initializing Firebase from FIREBASE_CREDENTIALS environment variable...")
            cred_dict = json.loads(firebase_creds_json)
            cred = credentials.Certificate(cred_dict)
            firebase_admin.initialize_app(cred)
            _firebase_initialized = True
            _firebase_init_method = "FIREBASE_CREDENTIALS env var"
            logger.info("✅ Firebase initialized successfully from FIREBASE_CREDENTIALS")
            logger.info(f"📊 Project ID: {cred_dict.get('project_id', 'N/A')}")
            return
        
        # Method 2: Try to build credentials from individual env variables
        if os.getenv('FIREBASE_PROJECT_ID'):
            logger.info("� Initializing Firebase from individual environment variables...")
            cred_dict = {
                "type": "service_account",
                "project_id": os.getenv('FIREBASE_PROJECT_ID'),
                "private_key_id": os.getenv('FIREBASE_PRIVATE_KEY_ID'),
                "private_key": os.getenv('FIREBASE_PRIVATE_KEY', '').replace('\\n', '\n'),
                "client_email": os.getenv('FIREBASE_CLIENT_EMAIL'),
                "client_id": os.getenv('FIREBASE_CLIENT_ID'),
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
                "client_x509_cert_url": os.getenv('FIREBASE_CLIENT_CERT_URL')
            }
            cred = credentials.Certificate(cred_dict)
            firebase_admin.initialize_app(cred)
            _firebase_initialized = True
            _firebase_init_method = "Individual env vars"
            logger.info("✅ Firebase initialized successfully from individual environment variables")
            logger.info(f"📊 Project ID: {cred_dict.get('project_id', 'N/A')}")
            return
        
        # Method 3: Fall back to JSON file
        if os.path.exists("firebase-credentials.json"):
            logger.info("� Initializing Firebase from firebase-credentials.json file...")
            cred = credentials.Certificate("firebase-credentials.json")
            firebase_admin.initialize_app(cred)
            _firebase_initialized = True
            _firebase_init_method = "firebase-credentials.json file"
            logger.info("✅ Firebase initialized successfully from JSON file")
            logger.warning("⚠️  Consider using environment variables for production")
        else:
            logger.debug("No Firebase credentials found. FCM disabled.")
            _firebase_initialized = False
            _firebase_init_method = None
            _firebase_init_error = "No credentials found"
        
    except Exception as e:
        logger.error(f"❌ Failed to initialize Firebase: {e}")
        logger.error(f"   Error type: {type(e).__name__}")
        _firebase_initialized = False
        _firebase_init_method = None
        _firebase_init_error = str(e)
        logger.warning("⚠️  Firebase notifications will not work until credentials are configured")

def get_firebase_status():
    """Get Firebase initialization status."""
    return {
        "initialized": _firebase_initialized,
        "method": _firebase_init_method,
        "error": _firebase_init_error
    }

# Initialize on import
initialize_firebase()


class FCMNotification:
    """Firebase Cloud Messaging notification sender"""
    
    @staticmethod
    def send_notification(
        fcm_token: str,
        title: str,
        body: str,
        data: Optional[Dict[str, str]] = None,
        image_url: Optional[str] = None,
    ) -> Dict[str, any]:
        """
        Send notification to a single device
        
        Args:
            fcm_token: Device FCM token
            title: Notification title
            body: Notification body/message
            data: Additional data payload (optional)
            image_url: Image URL for rich notification (optional)
            
        Returns:
            Dict with success status and message ID or error
        """
        # Check if Firebase is initialized
        if not _firebase_initialized:
            logger.error("❌ Cannot send notification - Firebase not initialized")
            logger.error(f"   Initialization error: {_firebase_init_error}")
            return {
                "success": False,
                "message_id": None,
                "error": "Firebase not initialized",
                "error_type": "NOT_INITIALIZED"
            }
        
        try:
            # Create notification
            notification = messaging.Notification(
                title=title,
                body=body,
                image=image_url if image_url else None,
            )
            
            # Create message
            message = messaging.Message(
                notification=notification,
                data=data if data else {},
                token=fcm_token,
                android=messaging.AndroidConfig(
                    priority='high',
                    notification=messaging.AndroidNotification(
                        icon='@mipmap/ic_launcher',
                        color='#0AE5D1',  # App accent color
                        sound='default',
                    ),
                ),
                apns=messaging.APNSConfig(
                    payload=messaging.APNSPayload(
                        aps=messaging.Aps(
                            sound='default',
                            badge=1,
                        ),
                    ),
                ),
            )
            
            # Send message
            response = messaging.send(message)
            logger.info(f"📨 Notification sent successfully: {response}")
            
            return {
                "success": True,
                "message_id": response,
                "error": None,
                "error_type": None
            }
            
        except messaging.UnregisteredError as e:
            logger.warning(f"⚠️  Invalid/unregistered FCM token: {str(e)}")
            return {
                "success": False,
                "message_id": None,
                "error": "Invalid or unregistered FCM token",
                "error_type": "UNREGISTERED_TOKEN"
            }
            
        except messaging.SenderIdMismatchError as e:
            logger.error(f"❌ FCM token belongs to different project: {str(e)}")
            logger.error("   SOLUTION: Ensure the FCM token is from the same Firebase project")
            return {
                "success": False,
                "message_id": None,
                "error": "FCM token project mismatch",
                "error_type": "PROJECT_MISMATCH"
            }
            
        except messaging.QuotaExceededError as e:
            logger.error(f"❌ FCM quota exceeded: {str(e)}")
            return {
                "success": False,
                "message_id": None,
                "error": "FCM quota exceeded",
                "error_type": "QUOTA_EXCEEDED"
            }
            
        except Exception as e:
            error_str = str(e)
            
            # Handle "Requested entity was not found" error
            if "Requested entity was not found" in error_str or "NOT_FOUND" in error_str:
                logger.error("❌ Firebase project or entity not found")
                logger.error("   POSSIBLE CAUSES:")
                logger.error("   1. Firebase credentials are from a different project than the FCM token")
                logger.error("   2. The FCM token is invalid or expired")
                logger.error("   3. Service account lacks necessary permissions")
                logger.error("   SOLUTION: Verify Firebase project consistency between backend and frontend")
                return {
                    "success": False,
                    "message_id": None,
                    "error": "Firebase entity not found - project mismatch",
                    "error_type": "ENTITY_NOT_FOUND"
                }
            
            # Handle permission errors
            elif "PERMISSION_DENIED" in error_str or "permission" in error_str.lower():
                logger.error(f"❌ Permission denied: {error_str}")
                logger.error("   SOLUTION: Ensure service account has 'Firebase Cloud Messaging API' enabled")
                return {
                    "success": False,
                    "message_id": None,
                    "error": "Permission denied",
                    "error_type": "PERMISSION_DENIED"
                }
            
            # Generic error
            else:
                logger.error(f"❌ Failed to send notification: {error_str}")
                logger.error(f"   Error type: {type(e).__name__}")
                return {
                    "success": False,
                    "message_id": None,
                    "error": error_str,
                    "error_type": "UNKNOWN"
                }
    
    @staticmethod
    def send_to_multiple_users(
        fcm_tokens: List[str],
        title: str,
        body: str,
        data: Optional[Dict[str, str]] = None,
    ) -> Dict[str, any]:
        """
        Send notification to multiple devices
        
        Args:
            fcm_tokens: List of device FCM tokens
            title: Notification title
            body: Notification body/message
            data: Additional data payload (optional)
            
        Returns:
            Dict with success count and failed tokens
        """
        try:
            # Create multicast message
            message = messaging.MulticastMessage(
                notification=messaging.Notification(
                    title=title,
                    body=body,
                ),
                data=data if data else {},
                tokens=fcm_tokens,
                android=messaging.AndroidConfig(
                    priority='high',
                    notification=messaging.AndroidNotification(
                        icon='@mipmap/ic_launcher',
                        color='#0AE5D1',
                        sound='default',
                    ),
                ),
            )
            
            # Send multicast
            response = messaging.send_multicast(message)
            
            logger.info(f"📨 Multicast sent: {response.success_count} success, {response.failure_count} failed")
            
            # Collect failed tokens
            failed_tokens = []
            if response.failure_count > 0:
                for idx, result in enumerate(response.responses):
                    if not result.success:
                        failed_tokens.append(fcm_tokens[idx])
                        logger.warning(f"Failed token: {fcm_tokens[idx]}, error: {result.exception}")
            
            return {
                "success": True,
                "success_count": response.success_count,
                "failure_count": response.failure_count,
                "failed_tokens": failed_tokens
            }
            
        except Exception as e:
            logger.error(f"❌ Failed to send multicast: {e}")
            return {
                "success": False,
                "success_count": 0,
                "failure_count": len(fcm_tokens),
                "error": str(e)
            }
    
    @staticmethod
    def send_to_topic(
        topic: str,
        title: str,
        body: str,
        data: Optional[Dict[str, str]] = None,
    ) -> Dict[str, any]:
        """
        Send notification to all users subscribed to a topic
        
        Args:
            topic: Topic name (e.g., 'all_users', 'doctors')
            title: Notification title
            body: Notification body/message
            data: Additional data payload (optional)
            
        Returns:
            Dict with success status and message ID
        """
        try:
            message = messaging.Message(
                notification=messaging.Notification(
                    title=title,
                    body=body,
                ),
                data=data if data else {},
                topic=topic,
                android=messaging.AndroidConfig(
                    priority='high',
                    notification=messaging.AndroidNotification(
                        icon='@mipmap/ic_launcher',
                        color='#0AE5D1',
                        sound='default',
                    ),
                ),
            )
            
            response = messaging.send(message)
            logger.info(f"📨 Topic notification sent to '{topic}': {response}")
            
            return {
                "success": True,
                "message_id": response,
                "error": None
            }
            
        except Exception as e:
            logger.error(f"❌ Failed to send topic notification: {e}")
            return {
                "success": False,
                "message_id": None,
                "error": str(e)
            }


# ============================ NOTIFICATION TEMPLATES ============================

def send_sharing_request_notification(fcm_token: str, requester_name: str, document_type: str, request_id: str):
    """Send document sharing request notification"""
    return FCMNotification.send_notification(
        fcm_token=fcm_token,
        title="📤 Document Share Request",
        body=f"{requester_name} wants to access your {document_type}",
        data={
            "action": "sharing_request",
            "request_id": request_id,
            "requester": requester_name,
        }
    )


def send_sharing_approved_notification(fcm_token: str, owner_name: str, document_type: str):
    """Send notification when share request is approved"""
    return FCMNotification.send_notification(
        fcm_token=fcm_token,
        title="✅ Access Granted",
        body=f"{owner_name} has shared their {document_type} with you",
        data={
            "action": "sharing_approved",
            "owner": owner_name,
        }
    )


def send_file_shared_notification(fcm_token: str, sender_name: str, file_name: str, session_id: str):
    """Send notification when a file is directly shared with a user"""
    return FCMNotification.send_notification(
        fcm_token=fcm_token,
        title="📥 File Shared with You",
        body=f"{sender_name} shared a file: {file_name}",
        data={
            "action": "file_shared",
            "sender": sender_name,
            "file_name": file_name,
            "session_id": session_id
        }
    )


def send_medical_reminder_notification(fcm_token: str, title: str, message: str, reminder_id: str):
    """Send medical appointment/reminder notification"""
    return FCMNotification.send_notification(
        fcm_token=fcm_token,
        title=f"🏥 {title}",
        body=message,
        data={
            "action": "medical_reminder",
            "reminder_id": reminder_id,
        }
    )


def send_system_alert_notification(fcm_token: str, title: str, message: str):
    """Send system alert notification"""
    return FCMNotification.send_notification(
        fcm_token=fcm_token,
        title=f"⚠️ {title}",
        body=message,
        data={
            "action": "system_alert",
        }
    )


# ============================ USAGE EXAMPLES ============================

if __name__ == "__main__":
    # Example: Send sharing request notification
    result = send_sharing_request_notification(
        fcm_token="user_device_fcm_token_here",
        requester_name="John Doe",
        document_type="Documents",
        request_id="req_12345"
    )
    print(f"Result: {result}")
    
    # Example: Send to multiple users
    result = FCMNotification.send_to_multiple_users(
        fcm_tokens=["token1", "token2", "token3"],
        title="System Maintenance",
        body="The app will undergo maintenance tonight at 10 PM",
        data={"action": "system_alert"}
    )
    print(f"Multicast result: {result}")

