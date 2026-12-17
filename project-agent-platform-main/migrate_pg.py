from app.database.database import engine
from sqlalchemy import text

try:
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE integration_providers ADD COLUMN IF NOT EXISTS aliases JSONB DEFAULT '[]'::jsonb;"))
        print("Successfully added 'aliases' column to integration_providers in Postgres.")
except Exception as e:
    print(f"Error migrating Postgres: {e}")
