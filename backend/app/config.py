import logging
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

BASE = Path(__file__).resolve().parent.parent
load_dotenv(BASE / ".env")

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://127.0.0.1:27017")
MONGODB_DB = os.getenv("MONGODB_DB", "cura")
DEMO_MODE = os.getenv("DEMO_MODE", "false").lower() == "true"
PORT = int(os.getenv("PORT", "8000"))

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "")
if len(JWT_SECRET_KEY) < 32 or JWT_SECRET_KEY.startswith("change-me"):
    # Never fall back to a known key: a random one only costs a re-login after restart.
    JWT_SECRET_KEY = secrets.token_hex(32)
    logging.getLogger("cura").warning("JWT_SECRET_KEY not set; using a random key for this run.")
