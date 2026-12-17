from sqlalchemy import Column, Integer, String, Boolean, DateTime, BigInteger, UniqueConstraint
from sqlalchemy.sql import func
from app.database.database import Base


class GoogleWatchChannel(Base):
    """Tracks active Google push watches (Gmail / Calendar / Drive) per user."""

    __tablename__ = "google_watch_channels"
    __table_args__ = (
        UniqueConstraint("user_id", "service_name", name="uq_google_watch_user_service"),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index=True, nullable=False)
    service_name = Column(String, index=True, nullable=False)  # e.g., "gmail", "calendar"
    # Stable per-user channel key (NOT the shared Pub/Sub topic name)
    channel_id = Column(String, unique=True, index=True, nullable=False)
    resource_id = Column(String, nullable=True)
    is_active = Column(Boolean, default=True)

    # Gmail users.watch returns historyId + expiration (ms)
    last_history_id = Column(String, nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
