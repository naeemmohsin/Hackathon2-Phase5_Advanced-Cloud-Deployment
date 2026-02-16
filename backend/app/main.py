import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.config import get_settings
from app.database import init_db, get_session
from app.logging_config import setup_logging
from app.mcp.server import mcp

setup_logging("todo-backend")
logger = logging.getLogger(__name__)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events."""
    init_db()
    logger.info("Backend started", extra={"port": 8000, "dapr": "enabled"})
    yield
    logger.info("Shutting down gracefully")


app = FastAPI(
    title="Todo API",
    description="A secure, multi-user Todo application API",
    version="1.0.0",
    lifespan=lifespan,
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check():
    """Liveness probe — is the process alive?"""
    return {"status": "healthy"}


@app.get("/ready")
def readiness_check():
    """Readiness probe — can we serve traffic? Checks DB connectivity."""
    try:
        with next(get_session()) as session:
            session.exec(text("SELECT 1"))
        return {"status": "ready"}
    except Exception:
        raise HTTPException(status_code=503, detail="Database unavailable")


# Import and include routers
from app.api.auth import router as auth_router
from app.api.tasks import router as tasks_router
from app.api.chat import router as chat_router
from app.api.tags import router as tags_router

app.include_router(auth_router, prefix="/auth", tags=["Authentication"])
app.include_router(tasks_router, prefix="/tasks", tags=["Tasks"])
app.include_router(tags_router, prefix="/tags", tags=["Tags"])
app.include_router(chat_router, tags=["Chat"])

# Mount MCP server for AI agent tooling
# Import tools to register them with the MCP server
from app.mcp import tools  # noqa: F401

# Mount the MCP server at /mcp path
app.mount("/mcp", mcp.sse_app())
