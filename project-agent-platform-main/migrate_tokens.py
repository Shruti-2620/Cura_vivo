import sys
import os
sys.path.append('d:\\PROJECT AGENT\\backend')
from app.database.database import engine
from sqlalchemy import text

with engine.connect() as conn:
    try:
        conn.execute(text("ALTER TABLE users ADD COLUMN total_tokens_used INTEGER DEFAULT 0;"))
        conn.commit()
        print("Migration successful: Added total_tokens_used to users table.")
    except Exception as e:
        print(f"Migration failed or already applied: {e}")
