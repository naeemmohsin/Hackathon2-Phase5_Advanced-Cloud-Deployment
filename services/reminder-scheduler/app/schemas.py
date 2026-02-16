"""Event schemas for the reminder-scheduler service."""

import uuid
from datetime import datetime, timezone

from pydantic import BaseModel, Field


class ReminderPayload(BaseModel):
    """Payload for ReminderTriggered events."""

    task_title: str
    due_date: str = None


class ReminderEvent(BaseModel):
    """ReminderTriggered event published to the 'reminders' topic."""

    event_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    event_type: str = "ReminderTriggered"
    event_version: str = "v1"
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%S.%f"
        )[:-3]
        + "Z"
    )
    source: str = "reminder-scheduler"
    task_id: str
    user_id: str
    payload: ReminderPayload
