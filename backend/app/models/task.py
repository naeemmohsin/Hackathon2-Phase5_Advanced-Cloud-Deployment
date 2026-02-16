import uuid
from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, List, Optional
from sqlmodel import SQLModel, Field, Relationship

if TYPE_CHECKING:
    from app.models.user import User

from app.models.tag import TaskTag, Tag


class TaskPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class RecurrenceRule(str, Enum):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"


class Task(SQLModel, table=True):
    """Task model representing a todo item."""

    __tablename__ = "task"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    title: str = Field(max_length=500)
    is_completed: bool = Field(default=False)
    owner_id: uuid.UUID = Field(foreign_key="user.id", index=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    # New fields (Spec-8)
    priority: str = Field(default="medium", max_length=10)
    description: Optional[str] = Field(default=None, max_length=2000)
    due_date: Optional[datetime] = Field(default=None)
    reminder_time: Optional[datetime] = Field(default=None)
    reminder_fired: bool = Field(default=False)
    recurrence_rule: Optional[str] = Field(default=None, max_length=10)

    # Relationships
    owner: Optional["User"] = Relationship(back_populates="tasks")
    tags: List[Tag] = Relationship(
        back_populates="tasks", link_model=TaskTag
    )
