# Contract: Observability Standards

**Feature**: 009-production-deployment
**Date**: 2026-02-14

## 1. Structured JSON Logging (FR-013)

### Log Format

All Python services MUST emit JSON-formatted logs to stdout:

```json
{
  "timestamp": "2026-02-14T10:30:00.000Z",
  "level": "INFO",
  "service": "todo-backend",
  "message": "Task created",
  "action": "task_created",
  "task_id": "uuid",
  "user_id": "uuid",
  "request_id": "uuid"
}
```

### Implementation

Add `python-json-logger` to all service `requirements.txt` files.

```python
import logging
from pythonjsonlogger import jsonlogger

def setup_logging(service_name: str, level: str = "INFO"):
    handler = logging.StreamHandler()
    formatter = jsonlogger.JsonFormatter(
        fmt="%(asctime)s %(levelname)s %(name)s %(message)s",
        rename_fields={"asctime": "timestamp", "levelname": "level"},
        datefmt="%Y-%m-%dT%H:%M:%S.%fZ",
    )
    handler.setFormatter(formatter)

    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(getattr(logging, level.upper()))

    # Add service name to all records
    old_factory = logging.getLogRecordFactory()
    def record_factory(*args, **kwargs):
        record = old_factory(*args, **kwargs)
        record.service = service_name
        return record
    logging.setLogRecordFactory(record_factory)
```

### Per-Service Setup

| Service | service_name | Call in main.py |
|---------|-------------|-----------------|
| backend | "todo-backend" | `setup_logging("todo-backend")` |
| audit-consumer | "audit-consumer" | `setup_logging("audit-consumer")` |
| notification-consumer | "notification-consumer" | `setup_logging("notification-consumer")` |
| reminder-scheduler | "reminder-scheduler" | `setup_logging("reminder-scheduler")` |

## 2. Health Probes (FR-014)

### Endpoint Contract

| Endpoint | Purpose | Probe Type | Response |
|----------|---------|-----------|----------|
| `GET /health` | Is the process alive? | Liveness | `{"status": "healthy"}` |
| `GET /ready` | Can it serve traffic? | Readiness | `{"status": "ready"}` or 503 |

### Readiness Check Logic

```python
@app.get("/ready")
async def readiness():
    """Check database connectivity."""
    try:
        with get_session() as session:
            session.exec(text("SELECT 1"))
        return {"status": "ready"}
    except Exception:
        raise HTTPException(status_code=503, detail="Database unavailable")
```

### Helm Probe Configuration

```yaml
livenessProbe:
  httpGet:
    path: /health
    port: http
  initialDelaySeconds: 10
  periodSeconds: 10
  failureThreshold: 3
readinessProbe:
  httpGet:
    path: /ready
    port: http
  initialDelaySeconds: 5
  periodSeconds: 5
  failureThreshold: 3
startupProbe:
  httpGet:
    path: /health
    port: http
  initialDelaySeconds: 5
  periodSeconds: 5
  failureThreshold: 30    # 150s total startup budget
```

## 3. Graceful Shutdown (FR-020)

### Pattern

```python
import signal
import asyncio

shutdown_event = asyncio.Event()

def handle_sigterm(*args):
    shutdown_event.set()

signal.signal(signal.SIGTERM, handle_sigterm)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info("Service starting")
    yield
    # Shutdown
    logger.info("Shutting down gracefully")
    # Close DB connections, cancel background tasks
```

### Kubernetes terminationGracePeriodSeconds

All Deployments MUST set `terminationGracePeriodSeconds: 30` to allow
in-flight requests to complete before SIGKILL.
