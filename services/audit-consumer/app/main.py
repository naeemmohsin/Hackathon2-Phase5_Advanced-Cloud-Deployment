"""Audit consumer FastAPI application — subscribes to task-events via Dapr."""

import logging
import sys
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Depends, HTTPException
from sqlmodel import Session
from sqlalchemy import text

from .database import init_db, get_session

# Add backend app to path for shared logging_config
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "backend"))
try:
    from app.logging_config import setup_logging
except ImportError:
    # Fallback: inline setup if backend not available (e.g., Docker container)
    from pythonjsonlogger import jsonlogger

    def setup_logging(service_name: str, level: str = "INFO") -> None:
        handler = logging.StreamHandler()
        formatter = jsonlogger.JsonFormatter(
            fmt="%(asctime)s %(levelname)s %(name)s %(message)s",
            rename_fields={"asctime": "timestamp", "levelname": "level"},
            datefmt="%Y-%m-%dT%H:%M:%S",
        )
        handler.setFormatter(formatter)
        root = logging.getLogger()
        root.handlers = [handler]
        root.setLevel(getattr(logging, level.upper(), logging.INFO))
        old_factory = logging.getLogRecordFactory()

        def record_factory(*args, **kwargs):
            record = old_factory(*args, **kwargs)
            record.service = service_name
            return record

        logging.setLogRecordFactory(record_factory)


setup_logging("audit-consumer")
logger = logging.getLogger(__name__)

from .handler import handle_task_event


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database tables on startup."""
    init_db()
    logger.info("Audit consumer started", extra={"port": 8001})
    yield
    logger.info("Shutting down gracefully")


app = FastAPI(
    title="Audit Consumer",
    description="Subscribes to task-events and persists immutable audit records",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/dapr/subscribe")
def subscribe():
    """Return Dapr subscription configuration."""
    return [
        {
            "pubsubname": "todo-pubsub",
            "topic": "task-events",
            "route": "/events/task-events",
        }
    ]


@app.post("/events/task-events")
async def receive_task_event(
    request: Request,
    db: Session = Depends(get_session),
):
    """Receive a task event from Dapr and process it."""
    event_data = await request.json()
    return handle_task_event(event_data, db)


@app.get("/health")
def health():
    """Liveness probe."""
    return {"status": "healthy", "consumer": "audit-consumer"}


@app.get("/ready")
def readiness():
    """Readiness probe — checks DB connectivity."""
    try:
        with next(get_session()) as session:
            session.exec(text("SELECT 1"))
        return {"status": "ready"}
    except Exception:
        raise HTTPException(status_code=503, detail="Database unavailable")
