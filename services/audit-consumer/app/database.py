"""Database engine and session management for the audit consumer."""

from sqlmodel import SQLModel, Session, create_engine

from .config import get_settings

settings = get_settings()

engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
)


def init_db() -> None:
    """Create all tables (audit_record, processed_event)."""
    from . import models  # noqa: F401 — ensure models are registered

    SQLModel.metadata.create_all(engine)


def get_session():
    """FastAPI dependency that yields a database session."""
    with Session(engine) as session:
        yield session
