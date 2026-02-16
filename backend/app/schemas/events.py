"""Event schemas for task domain events published via Dapr Pub/Sub."""

import uuid
from datetime import datetime, timezone
from typing import List, Literal, Optional, Union

from pydantic import BaseModel, Field


class TaskEventPayload(BaseModel):
    """Payload for TaskCreated, TaskUpdated, and TaskCompleted events."""

    title: str
    is_completed: bool
    created_at: str
    updated_at: str
    # Spec-8 additive fields (backward-compatible)
    priority: Optional[str] = None
    description: Optional[str] = None
    due_date: Optional[str] = None
    reminder_time: Optional[str] = None
    recurrence_rule: Optional[str] = None
    tags: Optional[List[str]] = None


class TaskDeletedPayload(BaseModel):
    """Minimal payload for TaskDeleted events."""

    task_id: str
    user_id: str


class TaskEvent(BaseModel):
    """Domain event published to the task-events topic via Dapr Pub/Sub."""

    event_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    event_type: Literal["TaskCreated", "TaskUpdated", "TaskCompleted", "TaskDeleted"]
    event_version: str = "v1"
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%S.%f"
        )[:-3]
        + "Z"
    )
    source: str = "todo-backend"
    user_id: str
    task_id: str
    payload: Union[TaskEventPayload, TaskDeletedPayload]


def build_task_event(
    task,
    event_type: str,
    owner_id: uuid.UUID,
) -> TaskEvent:
    """Build a TaskEvent from a Task model instance and event type.

    Args:
        task: Task SQLModel instance (or dict with task_id/user_id for deletes).
        event_type: One of TaskCreated, TaskUpdated, TaskCompleted, TaskDeleted.
        owner_id: UUID of the task owner.

    Returns:
        TaskEvent ready for publishing.
    """
    if event_type == "TaskDeleted":
        payload = TaskDeletedPayload(
            task_id=str(task.id) if hasattr(task, "id") else str(task["task_id"]),
            user_id=str(owner_id),
        )
        task_id = str(task.id) if hasattr(task, "id") else str(task["task_id"])
    else:
        # Build tag name list from relationship if available
        tag_names = None
        if hasattr(task, "tags") and task.tags is not None:
            tag_names = [t.name for t in task.tags]

        payload = TaskEventPayload(
            title=task.title,
            is_completed=task.is_completed,
            created_at=task.created_at.isoformat() + "Z",
            updated_at=task.updated_at.isoformat() + "Z",
            priority=getattr(task, "priority", None),
            description=getattr(task, "description", None),
            due_date=task.due_date.isoformat() + "Z" if getattr(task, "due_date", None) else None,
            reminder_time=task.reminder_time.isoformat() + "Z" if getattr(task, "reminder_time", None) else None,
            recurrence_rule=getattr(task, "recurrence_rule", None),
            tags=tag_names,
        )
        task_id = str(task.id)

    return TaskEvent(
        event_type=event_type,
        user_id=str(owner_id),
        task_id=task_id,
        payload=payload,
    )
