from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from dotenv import load_dotenv
import os

load_dotenv()

DB_TYPE = os.getenv("DB_TYPE", "sqlite").lower()

if DB_TYPE == "postgres":
    PG_HOST = os.getenv("PG_HOST", "localhost")
    PG_PORT_ENV = os.getenv("PG_PORT", "5432")
    PG_PORT = int(PG_PORT_ENV) if PG_PORT_ENV else 5432
    PG_USERNAME = os.getenv("PG_USERNAME", "postgres")
    PG_PASSWORD = os.getenv("PG_PASSWORD", "postgres")
    PG_DATABASE = os.getenv("PG_DATABASE", "postgres")
    
    DATABASE_URL = os.getenv("DATABASE_URL", f"postgresql+psycopg2://{PG_USERNAME}:{PG_PASSWORD}@{PG_HOST}:{PG_PORT}/{PG_DATABASE}")
    
    engine = create_engine(
        DATABASE_URL,
        pool_size=int(os.getenv("DB_POOL_SIZE", "40")),
        max_overflow=int(os.getenv("DB_MAX_OVERFLOW", "20")),
        pool_recycle=300,
        pool_pre_ping=True,
        echo=False
    )
else:
    # Default to SQLite
    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./app.db")
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False},
        echo=False
    )
    
    from sqlalchemy import event
    from sqlalchemy.engine import Engine
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()

# Create session
SessionLocal = sessionmaker(autoflush=False,autocommit=False,bind=engine)
# Base
Base = declarative_base()

# Dependancy for FastAPI
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()