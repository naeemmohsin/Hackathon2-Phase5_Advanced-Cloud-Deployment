"""Tag-related Pydantic schemas for request/response validation."""

from uuid import UUID

from pydantic import BaseModel, Field


class CreateTagRequest(BaseModel):
    """Schema for creating a new tag."""

    name: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Tag name",
    )


class TagResponse(BaseModel):
    """Schema for tag data in responses."""

    id: UUID
    name: str
    owner_id: UUID

    class Config:
        from_attributes = True
