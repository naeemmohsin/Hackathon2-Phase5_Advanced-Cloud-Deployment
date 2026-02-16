"""Task service - business logic for task operations."""

import calendar
import logging
from datetime import datetime, timedelta
from uuid import UUID
from typing import List, Optional

from fastapi import HTTPException, status
from sqlmodel import Session, select, col, case, or_

from ..models.task import Task, TaskPriority, RecurrenceRule
from ..models.tag import Tag, TaskTag
from ..schemas.events import build_task_event
from .event_publisher import publish_event

logger = logging.getLogger(__name__)


def _validate_tag_ids(db: Session, tag_ids: List[UUID], owner_id: UUID) -> List[Tag]:
    """Validate that all tag_ids exist and belong to the owner.

    Returns list of Tag objects if all valid.
    Raises HTTPException 404 if any tag is invalid.
    """
    tags = []
    for tag_id in tag_ids:
        statement = select(Tag).where(Tag.id == tag_id, Tag.owner_id == owner_id)
        tag = db.exec(statement).first()
        if not tag:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Tag '{tag_id}' not found or not owned by user",
            )
        tags.append(tag)
    return tags


def _validate_reminder_time(reminder_time: Optional[datetime], due_date: Optional[datetime]):
    """Validate reminder_time <= due_date when both are set."""
    if reminder_time and due_date and reminder_time > due_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="reminder_time must be before or equal to due_date",
        )


def _assign_tags(db: Session, task_id: UUID, tag_ids: List[UUID]):
    """Replace all TaskTag associations for a task with new ones."""
    # Delete existing associations
    existing = db.exec(
        select(TaskTag).where(TaskTag.task_id == task_id)
    ).all()
    for tt in existing:
        db.delete(tt)

    # Add new associations
    for tag_id in tag_ids:
        db.add(TaskTag(task_id=task_id, tag_id=tag_id))


def create_task(
    db: Session,
    title: str,
    owner_id: UUID,
    description: Optional[str] = None,
    priority: Optional[str] = "medium",
    due_date: Optional[datetime] = None,
    reminder_time: Optional[datetime] = None,
    recurrence_rule: Optional[str] = None,
    tag_ids: Optional[List[UUID]] = None,
) -> Task:
    """Create a new task for the specified owner."""
    # Validate priority value
    if priority and priority not in [p.value for p in TaskPriority]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid priority: {priority}. Must be low, medium, or high",
        )

    # Validate recurrence_rule value
    if recurrence_rule and recurrence_rule not in [r.value for r in RecurrenceRule]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid recurrence_rule: {recurrence_rule}. Must be daily, weekly, or monthly",
        )

    _validate_reminder_time(reminder_time, due_date)

    # Validate tag_ids if provided
    if tag_ids:
        _validate_tag_ids(db, tag_ids, owner_id)

    task = Task(
        title=title,
        owner_id=owner_id,
        description=description,
        priority=priority or "medium",
        due_date=due_date,
        reminder_time=reminder_time,
        recurrence_rule=recurrence_rule,
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    # Assign tags
    if tag_ids:
        _assign_tags(db, task.id, tag_ids)
        db.commit()
        db.refresh(task)

    # Publish TaskCreated event (fire-and-forget)
    event = build_task_event(task, "TaskCreated", owner_id)
    publish_event(event)

    return task


def list_tasks(
    db: Session,
    owner_id: UUID,
    search: Optional[str] = None,
    priority: Optional[str] = None,
    tag: Optional[str] = None,
    is_completed: Optional[bool] = None,
    due_date_from: Optional[datetime] = None,
    due_date_to: Optional[datetime] = None,
    sort_by: str = "created_at",
    sort_dir: str = "desc",
) -> List[Task]:
    """Get all tasks for the specified owner with optional filters and sorting."""
    statement = select(Task).where(Task.owner_id == owner_id)

    # Search filter (ILIKE on title + description)
    if search and search.strip():
        search_pattern = f"%{search}%"
        statement = statement.where(
            or_(
                col(Task.title).ilike(search_pattern),
                col(Task.description).ilike(search_pattern),
            )
        )

    # Priority filter
    if priority:
        statement = statement.where(Task.priority == priority)

    # Completion status filter
    if is_completed is not None:
        statement = statement.where(Task.is_completed == is_completed)

    # Due date range filter
    if due_date_from:
        statement = statement.where(Task.due_date >= due_date_from)
    if due_date_to:
        statement = statement.where(Task.due_date <= due_date_to)

    # Tag filter (join through TaskTag and Tag)
    if tag:
        statement = statement.join(TaskTag, Task.id == TaskTag.task_id).join(
            Tag, TaskTag.tag_id == Tag.id
        ).where(Tag.name == tag, Tag.owner_id == owner_id)

    # Sorting
    if sort_by == "priority":
        # Map priority to numeric for sorting: high=3, medium=2, low=1
        priority_order = case(
            (Task.priority == "high", 3),
            (Task.priority == "medium", 2),
            (Task.priority == "low", 1),
            else_=0,
        )
        if sort_dir == "asc":
            statement = statement.order_by(priority_order.asc())
        else:
            statement = statement.order_by(priority_order.desc())
    elif sort_by == "due_date":
        if sort_dir == "asc":
            # Nulls last for ascending
            statement = statement.order_by(
                case((Task.due_date.is_(None), 1), else_=0),  # type: ignore
                Task.due_date.asc(),  # type: ignore
            )
        else:
            # Nulls first for descending
            statement = statement.order_by(
                case((Task.due_date.is_(None), 0), else_=1),  # type: ignore
                Task.due_date.desc(),  # type: ignore
            )
    else:
        # Default: created_at
        if sort_dir == "asc":
            statement = statement.order_by(Task.created_at.asc())
        else:
            statement = statement.order_by(Task.created_at.desc())

    return list(db.exec(statement).all())


def get_task_by_id(db: Session, task_id: UUID, owner_id: UUID) -> Optional[Task]:
    """Get a specific task by ID, verifying ownership."""
    statement = select(Task).where(Task.id == task_id, Task.owner_id == owner_id)
    return db.exec(statement).first()


def update_task(
    db: Session,
    task_id: UUID,
    owner_id: UUID,
    title: Optional[str] = None,
    description: Optional[str] = ...,
    priority: Optional[str] = None,
    due_date: Optional[datetime] = ...,
    reminder_time: Optional[datetime] = ...,
    recurrence_rule: Optional[str] = ...,
    tag_ids: Optional[List[UUID]] = None,
) -> Optional[Task]:
    """Update a task, verifying ownership."""
    task = get_task_by_id(db, task_id, owner_id)
    if not task:
        return None

    if title is not None:
        task.title = title

    if description is not ...:
        task.description = description

    if priority is not None:
        if priority not in [p.value for p in TaskPriority]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid priority: {priority}. Must be low, medium, or high",
            )
        task.priority = priority

    if due_date is not ...:
        task.due_date = due_date
        # If due_date is cleared, also clear reminder_time
        if due_date is None:
            task.reminder_time = None
            task.reminder_fired = True

    if reminder_time is not ...:
        task.reminder_time = reminder_time
        if reminder_time is not None:
            # Re-arm the reminder
            task.reminder_fired = False

    if recurrence_rule is not ...:
        if recurrence_rule is not None and recurrence_rule not in [r.value for r in RecurrenceRule]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid recurrence_rule: {recurrence_rule}. Must be daily, weekly, or monthly",
            )
        task.recurrence_rule = recurrence_rule

    # Validate reminder_time <= due_date with the final values
    _validate_reminder_time(task.reminder_time, task.due_date)

    # Update tags if provided
    if tag_ids is not None:
        _validate_tag_ids(db, tag_ids, owner_id)
        _assign_tags(db, task.id, tag_ids)

    task.updated_at = datetime.utcnow()
    db.add(task)
    db.commit()
    db.refresh(task)

    # Publish TaskUpdated event (fire-and-forget)
    event = build_task_event(task, "TaskUpdated", owner_id)
    publish_event(event)

    return task


def delete_task(db: Session, task_id: UUID, owner_id: UUID) -> bool:
    """Delete a task, verifying ownership."""
    task = get_task_by_id(db, task_id, owner_id)
    if not task:
        return False

    # Cancel pending reminder (FR-015)
    task.reminder_fired = True

    # Capture task info before deletion for the event
    captured_task_id = task.id
    captured_owner_id = owner_id

    # Delete TaskTag associations first
    existing_tags = db.exec(
        select(TaskTag).where(TaskTag.task_id == task.id)
    ).all()
    for tt in existing_tags:
        db.delete(tt)

    db.delete(task)
    db.commit()

    # Publish TaskDeleted event with minimal payload (fire-and-forget)
    from types import SimpleNamespace
    deleted_ref = SimpleNamespace(id=captured_task_id)
    event = build_task_event(deleted_ref, "TaskDeleted", captured_owner_id)
    publish_event(event)

    return True


def compute_next_due_date(current_due_date: datetime, recurrence_rule: str) -> datetime:
    """Compute the next due date based on the recurrence rule.

    Handles month-end clamping for monthly recurrence (FR-020, SC-009).
    """
    if recurrence_rule == RecurrenceRule.DAILY:
        return current_due_date + timedelta(days=1)
    elif recurrence_rule == RecurrenceRule.WEEKLY:
        return current_due_date + timedelta(days=7)
    elif recurrence_rule == RecurrenceRule.MONTHLY:
        year = current_due_date.year
        month = current_due_date.month + 1
        if month > 12:
            month = 1
            year += 1
        # Clamp day to last day of target month
        last_day = calendar.monthrange(year, month)[1]
        day = min(current_due_date.day, last_day)
        return current_due_date.replace(year=year, month=month, day=day)
    else:
        raise ValueError(f"Unknown recurrence rule: {recurrence_rule}")


def toggle_task(db: Session, task_id: UUID, owner_id: UUID) -> Optional[Task]:
    """Toggle a task's completion status, verifying ownership.

    When toggling incomplete -> complete on a recurring task with due_date,
    generates the next occurrence (FR-008, FR-009, FR-010).
    """
    task = get_task_by_id(db, task_id, owner_id)
    if not task:
        return None

    was_incomplete = not task.is_completed
    task.is_completed = not task.is_completed
    task.updated_at = datetime.utcnow()

    # Cancel pending reminder on completion (FR-015)
    if task.is_completed:
        task.reminder_fired = True

    db.add(task)
    db.commit()
    db.refresh(task)

    # Publish TaskCompleted event (fire-and-forget)
    event_type = "TaskCompleted" if task.is_completed else "TaskUpdated"
    event = build_task_event(task, event_type, owner_id)
    publish_event(event)

    # Generate next occurrence for recurring tasks (FR-008)
    if (
        was_incomplete
        and task.is_completed
        and task.recurrence_rule
        and task.due_date
    ):
        next_due_date = compute_next_due_date(task.due_date, task.recurrence_rule)
        new_task = Task(
            title=task.title,
            description=task.description,
            owner_id=owner_id,
            priority=task.priority,
            due_date=next_due_date,
            recurrence_rule=task.recurrence_rule,
            reminder_fired=False,
        )
        db.add(new_task)
        db.commit()
        db.refresh(new_task)

        # Copy tag associations from original task (FR-009)
        original_tags = db.exec(
            select(TaskTag).where(TaskTag.task_id == task.id)
        ).all()
        for tt in original_tags:
            db.add(TaskTag(task_id=new_task.id, tag_id=tt.tag_id))
        if original_tags:
            db.commit()
            db.refresh(new_task)

        # Publish TaskCreated event for new recurring task (FR-010)
        new_event = build_task_event(new_task, "TaskCreated", owner_id)
        publish_event(new_event)

    return task
