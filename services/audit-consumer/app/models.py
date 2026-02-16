"""SQLModel models for the audit consumer service."""

import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlmodel import SQLModel, Field, Column, UniqueConstraint, Index
from sqlalchemy import JSON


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


class AuditRecord(SQLModel, table=True):
    """Immutable audit log entry. No update or delete operations permitted."""

    __tablename__ = "audit_record"
    __table_args__ = (
        Index("ix_audit_record_user_id", "user_id"),
        Index("ix_audit_record_task_id", "task_id"),
        Index("ix_audit_record_event_type", "event_type"),
        Index("ix_audit_record_received_at", "received_at"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    event_id: uuid.UUID = Field(nullable=False, unique=True)
    event_type: str = Field(max_length=50, nullable=False)
    event_version: str = Field(max_length=10, nullable=False)
    user_id: uuid.UUID = Field(nullable=False)
    task_id: uuid.UUID = Field(nullable=False)
    event_timestamp: datetime = Field(nullable=False)
    event_payload: Optional[Any] = Field(default=None, sa_column=Column(JSON))
    received_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
