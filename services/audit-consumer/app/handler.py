"""Event handler for the audit consumer — processes task events with idempotency."""

import logging
import uuid
from datetime import datetime, timezone

from sqlmodel import Session, select

from .config import get_settings
from .models import AuditRecord, ProcessedEvent

logger = logging.getLogger(__name__)
settings = get_settings()

REQUIRED_FIELDS = {"event_id", "event_type", "task_id", "user_id"}


def handle_task_event(event_data: dict, db: Session) -> dict:
    """Process a task event delivered by Dapr.

    Args:
        event_data: The CloudEvents envelope from Dapr (contains 'data' field).
        db: Database session.

    Returns:
        Dapr status dict: {"status": "SUCCESS"|"DROP"|"RETRY"}
    """
    # Extract the inner event from the CloudEvents envelope
    inner = event_data.get("data", event_data)

    # Validate required fields
    missing = REQUIRED_FIELDS - set(inner.keys())
    if missing:
        logger.error(
            "Malformed event — missing fields",
            extra={
                "action": "malformed_event_dropped",
                "missing_fields": list(missing),
                "raw_keys": list(inner.keys()),
            },
        )
        return {"status": "DROP"}

    event_id_str = inner["event_id"]

    try:
        event_uuid = uuid.UUID(event_id_str)
    except (ValueError, AttributeError):
        logger.error(
            "Invalid event_id format",
            extra={"action": "malformed_event_dropped", "event_id": event_id_str},
        )
        return {"status": "DROP"}

    # Idempotency check
    existing = db.exec(
        select(ProcessedEvent).where(
            ProcessedEvent.event_id == event_uuid,
            ProcessedEvent.consumer_name == settings.consumer_name,
        )
    ).first()

    if existing:
        logger.info(
            "Duplicate event skipped",
            extra={
                "action": "duplicate_event_skipped",
                "event_id": event_id_str,
                "consumer": settings.consumer_name,
            },
        )
        return {"status": "DROP"}

    try:
        # Parse event timestamp
        event_ts_str = inner.get("timestamp", "")
        try:
            event_timestamp = datetime.fromisoformat(
                event_ts_str.replace("Z", "+00:00")
            )
        except (ValueError, AttributeError):
            event_timestamp = datetime.now(timezone.utc)

        # Create immutable audit record
        audit_record = AuditRecord(
            event_id=event_uuid,
            event_type=inner["event_type"],
            event_version=inner.get("event_version", "v1"),
            user_id=uuid.UUID(inner["user_id"]),
            task_id=uuid.UUID(inner["task_id"]),
            event_timestamp=event_timestamp,
            event_payload=inner,
        )
        db.add(audit_record)

        # Record processed event for idempotency
        processed = ProcessedEvent(
            event_id=event_uuid,
            consumer_name=settings.consumer_name,
        )
        db.add(processed)

        db.commit()

        logger.info(
            "Audit record created",
            extra={
                "action": "audit_record_created",
                "event_id": event_id_str,
                "event_type": inner["event_type"],
                "task_id": inner["task_id"],
                "user_id": inner["user_id"],
            },
        )
        return {"status": "SUCCESS"}

    except Exception as exc:
        db.rollback()
        logger.error(
            "Event processing failed",
            extra={
                "action": "event_processing_failed",
                "event_id": event_id_str,
                "error": str(exc),
            },
        )
        return {"status": "RETRY"}
