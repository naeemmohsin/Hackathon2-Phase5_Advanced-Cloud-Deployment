"""Database module for the reminder-scheduler service."""

from sqlmodel import Session, SQLModel, create_engine

from .config import get_settings

settings = get_settings()
engine = create_engine(settings.database_url, echo=False)


def init_db():
    """Initialize database (tables should already exist from backend)."""
    pass


def get_session():
    """Get a database session."""
    with Session(engine) as session:
        yield session
