"""Reminder scheduler FastAPI application."""

import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException
from sqlmodel import Session
from sqlalchemy import text

from .config import get_settings
from .database import engine

# Inline structured JSON logging (services run in isolated containers)
try:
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

except ImportError:
    def setup_logging(service_name: str, level: str = "INFO") -> None:
        logging.basicConfig(level=getattr(logging, level.upper(), logging.INFO))


setup_logging("reminder-scheduler")
logger = logging.getLogger(__name__)

from .scheduler import poll_reminders

settings = get_settings()
last_poll_time: str = "never"


async def polling_loop():
    """Background polling loop that checks for pending reminders."""
    global last_poll_time
    while True:
        try:
            with Session(engine) as db:
                count = poll_reminders(db)
                last_poll_time = datetime.now(timezone.utc).isoformat()
                if count > 0:
                    logger.info(f"Processed {count} reminders")
        except Exception as exc:
            logger.error(f"Polling error: {exc}")

        await asyncio.sleep(settings.poll_interval_seconds)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan — starts the polling loop on startup."""
    task = asyncio.create_task(polling_loop())
    logger.info(
        "Reminder scheduler started",
        extra={"port": 8003, "poll_interval": settings.poll_interval_seconds},
    )
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    logger.info("Shutting down gracefully")


app = FastAPI(
    title="Reminder Scheduler",
    description="Polls for pending reminders and emits events",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/health")
def health_check():
    """Liveness probe."""
    return {
        "status": "healthy",
        "last_poll": last_poll_time,
    }


@app.get("/ready")
def readiness_check():
    """Readiness probe — checks DB connectivity."""
    try:
        with Session(engine) as session:
            session.exec(text("SELECT 1"))
        return {"status": "ready"}
    except Exception:
        raise HTTPException(status_code=503, detail="Database unavailable")
