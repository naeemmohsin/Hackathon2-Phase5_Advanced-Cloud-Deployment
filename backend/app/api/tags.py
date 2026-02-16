"""Tag management API endpoints."""

from uuid import UUID
from typing import List

from fastapi import APIRouter, HTTPException, status

from ..api.deps import DbSession, CurrentUser
from ..schemas.tag import CreateTagRequest, TagResponse
from ..services.tag import create_tag, list_tags, delete_tag

router = APIRouter(tags=["tags"])


@router.post("", response_model=TagResponse, status_code=status.HTTP_201_CREATED)
def create_new_tag(
    request: CreateTagRequest,
    db: DbSession,
    current_user: CurrentUser,
) -> TagResponse:
    """Create a new tag for the authenticated user."""
    tag = create_tag(
        db=db,
        name=request.name,
        owner_id=current_user.id,
    )
    return TagResponse(
        id=tag.id,
        name=tag.name,
        owner_id=tag.owner_id,
    )


@router.get("", response_model=List[TagResponse])
def get_all_tags(
    db: DbSession,
    current_user: CurrentUser,
) -> List[TagResponse]:
    """Get all tags for the authenticated user."""
    tags = list_tags(db=db, owner_id=current_user.id)
    return [
        TagResponse(id=tag.id, name=tag.name, owner_id=tag.owner_id)
        for tag in tags
    ]


@router.delete("/{tag_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_tag_by_id(
    tag_id: UUID,
    db: DbSession,
    current_user: CurrentUser,
) -> None:
    """Delete a tag."""
    success = delete_tag(
        db=db,
        tag_id=tag_id,
        owner_id=current_user.id,
    )
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tag not found or access denied",
        )
