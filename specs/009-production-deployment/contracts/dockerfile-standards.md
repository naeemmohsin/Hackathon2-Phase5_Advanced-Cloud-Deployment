# Contract: Dockerfile Standards

**Feature**: 009-production-deployment
**Date**: 2026-02-14

## Python Service Multi-Stage Template

All Python services (backend, audit-consumer, notification-consumer,
reminder-scheduler) MUST follow this pattern:

```dockerfile
# ---- Stage 1: Builder ----
FROM python:3.11-slim-bookworm AS builder

WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# ---- Stage 2: Runtime ----
FROM python:3.11-slim-bookworm

# Create non-root user
RUN groupadd -r appuser && useradd -r -g appuser -u 1001 appuser

WORKDIR /app

# Copy only installed packages from builder
COPY --from=builder /install /usr/local

# Copy application code
COPY ./app ./app

# Switch to non-root
USER appuser

EXPOSE <PORT>

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "<PORT>"]
```

## Frontend (Next.js) — Already Compliant

The existing frontend Dockerfile already uses 3-stage multi-stage builds
with non-root user. No changes needed.

## Standards Checklist

| Requirement | Description |
|-------------|-------------|
| Multi-stage | Builder stage installs deps; runtime stage is clean |
| Non-root | All containers run as UID 1001 |
| Base image | `python:3.11-slim-bookworm` (pinned distro) |
| No build tools | Final image has no pip, gcc, or setuptools |
| EXPOSE | Declares the service port |
| No secrets | No ENV with credentials; secrets mounted at runtime |
| .dockerignore | Excludes .git, __pycache__, .env, tests, docs |

## Image Tagging Strategy

```
<registry>/<service>:<git-sha>     # Immutable, CI/CD sets this
<registry>/<service>:latest        # Convenience, updated on main push
```

Local development (Minikube):
```
<service>:latest                   # pullPolicy: Never
```

## Target Image Sizes

| Service | Current (est.) | Target |
|---------|---------------|--------|
| backend | ~400MB | <200MB |
| frontend | ~200MB | <300MB |
| audit-consumer | ~300MB | <150MB |
| notification-consumer | ~300MB | <150MB |
| reminder-scheduler | ~300MB | <150MB |
