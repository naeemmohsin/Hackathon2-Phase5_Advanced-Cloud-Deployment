"""Tag service - business logic for tag operations."""

import logging
from uuid import UUID
from typing import List, Optional

from fastapi import HTTPException, status
from sqlmodel import Session, select

from ..models.tag import Tag

logger = logging.getLogger(__name__)


def create_tag(db: Session, name: str, owner_id: UUID) -> Tag:
    """Create a new tag scoped to the specified owner.

    Args:
        db: Database session
        name: Tag name
        owner_id: UUID of the tag owner

    Returns:
        Created Tag object

    Raises:
        HTTPException 409 if tag name already exists for this user
    """
    # Check for duplicate name (case-insensitive)
    statement = select(Tag).where(
        Tag.owner_id == owner_id,
        Tag.name == name,
    )
    existing = db.exec(statement).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Tag '{name}' already exists",
        )

    tag = Tag(name=name, owner_id=owner_id)
    db.add(tag)
    db.commit()
    db.refresh(tag)
    return tag


def list_tags(db: Session, owner_id: UUID) -> List[Tag]:
    """Get all tags for the specified owner, sorted alphabetically.

    Args:
        db: Database session
        owner_id: UUID of the tag owner

    Returns:
        List of Tag objects belonging to the owner
    """
    statement = select(Tag).where(Tag.owner_id == owner_id).order_by(Tag.name)
    return list(db.exec(statement).all())


def delete_tag(db: Session, tag_id: UUID, owner_id: UUID) -> bool:
    """Delete a tag, verifying ownership.

    Args:
        db: Database session
        tag_id: UUID of the tag
        owner_id: UUID of the expected owner

    Returns:
        True if tag was deleted, False if not found or not owned
    """
    statement = select(Tag).where(Tag.id == tag_id, Tag.owner_id == owner_id)
    tag = db.exec(statement).first()
    if not tag:
        return False

    db.delete(tag)
    db.commit()
    return True


def get_tag_by_id(db: Session, tag_id: UUID, owner_id: UUID) -> Optional[Tag]:
    """Get a tag by ID, verifying ownership."""
    statement = select(Tag).where(Tag.id == tag_id, Tag.owner_id == owner_id)
    return db.exec(statement).first()
