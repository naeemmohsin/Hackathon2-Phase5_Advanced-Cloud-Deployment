"""Reminder scheduler polling logic."""

import logging
from datetime import datetime, timezone

import httpx
from sqlmodel import Session, select, col

from .config import get_settings
from .schemas import ReminderEvent, ReminderPayload

logger = logging.getLogger(__name__)


def poll_reminders(db: Session) -> int:
    """Poll for pending reminders and publish ReminderTriggered events.

    Queries tasks where reminder_time <= now() AND reminder_fired = false
    AND is_completed = false. For each match, publishes a ReminderTriggered
    event to the "reminders" topic via Dapr Pub/Sub and sets reminder_fired=true.

    Returns the number of reminders processed.
    """
    # Import Task model here to avoid circular imports
    # We use raw SQL-like approach with text column names since we don't
    # import the backend's models directly
    from sqlmodel import text

    settings = get_settings()
    now = datetime.now(timezone.utc)

    # Query for unfired, pending reminders on incomplete tasks
    query = text(
        "SELECT id, title, owner_id, due_date, reminder_time "
        "FROM task "
        "WHERE reminder_time <= :now "
        "AND reminder_fired = false "
        "AND is_completed = false"
    )
    results = db.exec(query, params={"now": now})
    rows = results.all()

    processed = 0
    for row in rows:
        task_id = str(row[0])
        task_title = row[1]
        user_id = str(row[2])
        due_date = row[3]

        try:
            # Build reminder event
            event = ReminderEvent(
                task_id=task_id,
                user_id=user_id,
                payload=ReminderPayload(
                    task_title=task_title,
                    due_date=due_date.isoformat() + "Z" if due_date else None,
                ),
            )

            # Publish to "reminders" topic via Dapr
            url = (
                f"http://localhost:{settings.dapr_http_port}"
                f"/v1.0/publish/{settings.dapr_pubsub_name}/reminders"
            )
            response = httpx.post(url, json=event.model_dump(), timeout=5.0)
            response.raise_for_status()

            # Mark reminder as fired
            db.exec(
                text("UPDATE task SET reminder_fired = true WHERE id = :task_id"),
                params={"task_id": row[0]},
            )
            db.commit()

            logger.info(
                "Reminder fired",
                extra={
                    "task_id": task_id,
                    "user_id": user_id,
                    "event_id": event.event_id,
                },
            )
            processed += 1

        except Exception as exc:
            logger.error(
                "Failed to fire reminder",
                extra={"task_id": task_id, "error": str(exc)},
            )
            # Continue processing other reminders (don't fail batch)
            continue

    return processed
