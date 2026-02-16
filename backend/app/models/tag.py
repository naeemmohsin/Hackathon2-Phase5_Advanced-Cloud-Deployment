"""Tag and TaskTag models for many-to-many task-tag relationships."""

import uuid
from typing import TYPE_CHECKING, List, Optional

from sqlmodel import SQLModel, Field, Relationship, UniqueConstraint

if TYPE_CHECKING:
    from app.models.task import Task
    from app.models.user import User


class TaskTag(SQLModel, table=True):
    """Join table linking tasks and tags (many-to-many)."""

    __tablename__ = "task_tag"

    task_id: uuid.UUID = Field(foreign_key="task.id", primary_key=True)
    tag_id: uuid.UUID = Field(foreign_key="tag.id", primary_key=True)


class Tag(SQLModel, table=True):
    """User-scoped tag for task categorization."""

    __tablename__ = "tag"
    __table_args__ = (
        UniqueConstraint("name", "owner_id", name="uq_tag_name_owner"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    name: str = Field(max_length=100)
    owner_id: uuid.UUID = Field(foreign_key="user.id", index=True)

    # Relationships
    owner: Optional["User"] = Relationship(back_populates="tags")
    tasks: List["Task"] = Relationship(
        back_populates="tags", link_model=TaskTag
    )
