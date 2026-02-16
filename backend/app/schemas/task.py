"""Task-related Pydantic schemas for request/response validation."""

from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.schemas.tag import TagResponse


class CreateTaskRequest(BaseModel):
    """Schema for creating a new task."""

    title: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="Task title",
    )
    description: Optional[str] = Field(
        default=None,
        max_length=2000,
        description="Task description",
    )
    priority: Optional[str] = Field(
        default="medium",
        description="Priority level: low, medium, high",
    )
    due_date: Optional[datetime] = Field(
        default=None,
        description="Task due date (ISO 8601)",
    )
    reminder_time: Optional[datetime] = Field(
        default=None,
        description="Reminder time (ISO 8601)",
    )
    recurrence_rule: Optional[str] = Field(
        default=None,
        description="Recurrence rule: daily, weekly, monthly",
    )
    tag_ids: Optional[List[UUID]] = Field(
        default=None,
        description="List of tag IDs to assign",
    )

    @model_validator(mode="after")
    def validate_reminder_before_due_date(self):
        if self.reminder_time and self.due_date:
            if self.reminder_time > self.due_date:
                raise ValueError("reminder_time must be before or equal to due_date")
        return self


class UpdateTaskRequest(BaseModel):
    """Schema for updating a task."""

    title: Optional[str] = Field(
        default=None,
        min_length=1,
        max_length=500,
        description="Updated task title",
    )
    description: Optional[str] = Field(
        default=None,
        max_length=2000,
        description="Updated task description",
    )
    priority: Optional[str] = Field(
        default=None,
        description="Priority level: low, medium, high",
    )
    due_date: Optional[datetime] = Field(
        default=None,
        description="Task due date (ISO 8601)",
    )
    reminder_time: Optional[datetime] = Field(
        default=None,
        description="Reminder time (ISO 8601)",
    )
    recurrence_rule: Optional[str] = Field(
        default=None,
        description="Recurrence rule: daily, weekly, monthly",
    )
    tag_ids: Optional[List[UUID]] = Field(
        default=None,
        description="List of tag IDs to assign (replaces all)",
    )

    @model_validator(mode="after")
    def validate_reminder_before_due_date(self):
        if self.reminder_time and self.due_date:
            if self.reminder_time > self.due_date:
                raise ValueError("reminder_time must be before or equal to due_date")
        return self


class TaskResponse(BaseModel):
    """Schema for task data in responses."""

    id: UUID
    title: str
    description: Optional[str] = None
    is_completed: bool
    priority: str = "medium"
    due_date: Optional[datetime] = None
    reminder_time: Optional[datetime] = None
    recurrence_rule: Optional[str] = None
    is_overdue: bool = False
    owner_id: UUID
    created_at: datetime
    updated_at: datetime
    tags: List[TagResponse] = []

    class Config:
        from_attributes = True
