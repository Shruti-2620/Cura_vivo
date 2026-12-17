import firebase_admin
from firebase_admin import credentials, messaging
import os
import logging

logger = logging.getLogger("app.core.firebase")

# Path to your Firebase service account JSON
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SERVICE_ACCOUNT_PATH = os.path.join(BASE_DIR, "firebase_service_account.json")

try:
    if not firebase_admin._apps:
        cred = credentials.Certificate(SERVICE_ACCOUNT_PATH)
        firebase_admin.initialize_app(cred)
        logger.info("Firebase Admin initialized successfully")
except Exception as e:
    logger.error(f"Failed to initialize Firebase: {e}")


def send_fcm(token: str, title: str, body: str, data: dict | None = None):
    """
    Safe FCM sender — will never crash your FastAPI route.
    """

    logger.debug(f"🔥 send_fcm() called with token: {token}")

    # Quick validation before Firebase handles it
    if not token or len(token) < 30 or "Exponent" in token:
        logger.warning("❌ Invalid FCM token, skipping send.")
        return

    try:
        message = messaging.Message(
            token=token,
            notification=messaging.Notification(
                title=title,
                body=body,
            ),
            data=data or {},
        )

        response = messaging.send(message)
        logger.info(f"FCM sent: {response}")

    except Exception as e:
        logger.error(f"🔥 FCM ERROR: {e}")
