"""Event handler for the notification consumer — logs events with idempotency."""

import logging
import uuid

from sqlmodel import Session, select

from .config import get_settings
from .models import ProcessedEvent

logger = logging.getLogger(__name__)
settings = get_settings()

REQUIRED_FIELDS = {"event_id", "event_type", "task_id", "user_id"}


def handle_task_event(event_data: dict, db: Session) -> dict:
    """Process a task event delivered by Dapr.

    v1 behavior: Log received events for future notification processing.
    Actual notification delivery is Spec-8 scope.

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
        # Log the event for future notification processing (Spec-8 scope)
        logger.info(
            "Notification event received",
            extra={
                "action": "notification_event_received",
                "event_type": inner["event_type"],
                "task_id": inner["task_id"],
                "user_id": inner["user_id"],
                "event_id": event_id_str,
            },
        )

        # Record processed event for idempotency
        processed = ProcessedEvent(
            event_id=event_uuid,
            consumer_name=settings.consumer_name,
        )
        db.add(processed)
        db.commit()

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
