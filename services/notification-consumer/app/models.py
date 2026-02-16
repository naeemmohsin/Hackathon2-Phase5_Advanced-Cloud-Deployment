"""SQLModel models for the notification consumer service."""

import uuid
from datetime import datetime, timezone

from sqlmodel import SQLModel, Field, UniqueConstraint, Index


class ProcessedEvent(SQLModel, table=True):
    """Tracks processed events for consumer idempotency."""

    __tablename__ = "processed_event"
    __table_args__ = (
        UniqueConstraint("event_id", "consumer_name", name="uq_event_consumer"),
        Index("ix_processed_event_processed_at", "processed_at"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    event_id: uuid.UUID = Field(nullable=False)
    consumer_name: str = Field(max_length=100, nullable=False)
    processed_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
