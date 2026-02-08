from sqlmodel import SQLModel, Session, create_engine
from typing import Generator

from app.config import get_settings

settings = get_settings()

# Create database engine
engine = create_engine(
    settings.database_url,
    echo=False,  # Set to True for SQL query logging
    pool_pre_ping=True,  # Verify connections before use
)


def init_db() -> None:
    """Initialize database tables.

    Import all models here to ensure they are registered with SQLModel
    before creating tables.
    """
    # Import all models to register them with SQLModel metadata
    from app.models.user import User  # noqa: F401
    from app.models.task import Task  # noqa: F401
    from app.models.conversation import Conversation  # noqa: F401
    from app.models.message import Message  # noqa: F401

    SQLModel.metadata.create_all(engine)


def get_session() -> Generator[Session, None, None]:
    """Get database session."""
    with Session(engine) as session:
        yield session
