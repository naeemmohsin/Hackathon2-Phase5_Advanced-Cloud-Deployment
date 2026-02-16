"""Task management API endpoints."""

from datetime import datetime
from uuid import UUID
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query, status

from ..api.deps import DbSession, CurrentUser
from ..schemas.task import CreateTaskRequest, UpdateTaskRequest, TaskResponse
from ..schemas.tag import TagResponse
from ..services.task import create_task, list_tasks, update_task, delete_task, toggle_task

router = APIRouter(tags=["tasks"])


def _build_task_response(task) -> TaskResponse:
    """Build a TaskResponse from a Task model instance."""
    # Compute is_overdue (due_date < now AND not completed)
    is_overdue = False
    if task.due_date and not task.is_completed:
        is_overdue = task.due_date < datetime.utcnow()

    # Build tag list
    tags = []
    if hasattr(task, "tags") and task.tags:
        tags = [
            TagResponse(id=t.id, name=t.name, owner_id=t.owner_id)
            for t in task.tags
        ]

    return TaskResponse(
        id=task.id,
        title=task.title,
        description=task.description,
        is_completed=task.is_completed,
        priority=task.priority,
        due_date=task.due_date,
        reminder_time=task.reminder_time,
        recurrence_rule=task.recurrence_rule,
        is_overdue=is_overdue,
        owner_id=task.owner_id,
        created_at=task.created_at,
        updated_at=task.updated_at,
        tags=tags,
    )


@router.get("", response_model=List[TaskResponse])
def get_all_tasks(
    db: DbSession,
    current_user: CurrentUser,
    search: Optional[str] = Query(default=None, description="Search title/description"),
    priority: Optional[str] = Query(default=None, description="Filter by priority"),
    tag: Optional[str] = Query(default=None, description="Filter by tag name"),
    is_completed: Optional[bool] = Query(default=None, description="Filter by completion"),
    due_date_from: Optional[datetime] = Query(default=None, description="Due date from"),
    due_date_to: Optional[datetime] = Query(default=None, description="Due date to"),
    sort_by: str = Query(default="created_at", description="Sort by: due_date, priority, created_at"),
    sort_dir: str = Query(default="desc", description="Sort direction: asc, desc"),
) -> List[TaskResponse]:
    """Get all tasks for the authenticated user with optional search/filter/sort."""
    tasks = list_tasks(
        db=db,
        owner_id=current_user.id,
        search=search,
        priority=priority,
        tag=tag,
        is_completed=is_completed,
        due_date_from=due_date_from,
        due_date_to=due_date_to,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )
    return [_build_task_response(task) for task in tasks]


@router.post("", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_new_task(
    request: CreateTaskRequest,
    db: DbSession,
    current_user: CurrentUser,
) -> TaskResponse:
    """Create a new task for the authenticated user."""
    task = create_task(
        db=db,
        title=request.title,
        owner_id=current_user.id,
        description=request.description,
        priority=request.priority,
        due_date=request.due_date,
        reminder_time=request.reminder_time,
        recurrence_rule=request.recurrence_rule,
        tag_ids=request.tag_ids,
    )
    return _build_task_response(task)


@router.put("/{task_id}", response_model=TaskResponse)
def update_task_by_id(
    task_id: UUID,
    request: UpdateTaskRequest,
    db: DbSession,
    current_user: CurrentUser,
) -> TaskResponse:
    """Update a task."""
    task = update_task(
        db=db,
        task_id=task_id,
        owner_id=current_user.id,
        title=request.title,
        description=request.description if request.description is not None else ...,
        priority=request.priority,
        due_date=request.due_date if request.due_date is not None else ...,
        reminder_time=request.reminder_time if request.reminder_time is not None else ...,
        recurrence_rule=request.recurrence_rule if request.recurrence_rule is not None else ...,
        tag_ids=request.tag_ids,
    )

    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found or access denied",
        )

    return _build_task_response(task)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task_by_id(
    task_id: UUID,
    db: DbSession,
    current_user: CurrentUser,
) -> None:
    """Delete a task."""
    success = delete_task(
        db=db,
        task_id=task_id,
        owner_id=current_user.id,
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found or access denied",
        )


@router.patch("/{task_id}/toggle", response_model=TaskResponse)
def toggle_task_completion(
    task_id: UUID,
    db: DbSession,
    current_user: CurrentUser,
) -> TaskResponse:
    """Toggle a task's completion status.

    For recurring tasks with due_date, completing generates the next occurrence.
    """
    task = toggle_task(
        db=db,
        task_id=task_id,
        owner_id=current_user.id,
    )

    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found or access denied",
        )

    return _build_task_response(task)
