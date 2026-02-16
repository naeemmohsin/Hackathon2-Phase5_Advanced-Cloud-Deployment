# Implementation Plan: Event-Driven Task Architecture

**Branch**: `007-event-driven-tasks` | **Date**: 2026-02-14 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/007-event-driven-tasks/spec.md`

## Summary

Transform the existing task service into an event-producing service by publishing
structured domain events (TaskCreated, TaskUpdated, TaskCompleted, TaskDeleted)
to Kafka via Dapr Pub/Sub after every successful DB commit. Two independent
consumer services — Audit Log and Notification Trigger — subscribe to the
`task-events` topic. Consumers use a `processed_event` dedup table for
idempotency. The entire pipeline deploys on Minikube with Strimzi Kafka
and Dapr sidecars.

**Technical approach** (from [research.md](./research.md)):
- Dapr Pub/Sub HTTP API for event publishing (no direct Kafka client)
- Simplified CloudEvents-inspired JSON schema (forward-compatible to full CloudEvents)
- Post-commit fire-and-forget publishing with error logging
- Database-backed idempotency via `(event_id, consumer_name)` unique constraint
- Strimzi Kafka operator for Minikube deployment
- FastAPI consumer services with Dapr subscription endpoints

## Technical Context

**Language/Version**: Python 3.11
**Primary Dependencies**: FastAPI, SQLModel, httpx (Dapr HTTP calls), uvicorn, pydantic
**Storage**: Neon Serverless PostgreSQL (existing) — extended with `audit_record` and `processed_event` tables
**Testing**: pytest with httpx TestClient
**Target Platform**: Kubernetes (Minikube local, AKS/GKE/OKE production)
**Project Type**: Web application (backend + frontend + 2 consumer services)
**Performance Goals**: <200ms event publish latency (Minikube), <50ms API degradation
**Constraints**: Fire-and-forget publishing (no outbox in v1), at-least-once delivery
**Scale/Scope**: 2 new consumer services, 3 new DB tables, 1 Kafka topic, 4 event types

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Evidence |
|-----------|--------|----------|
| I. Spec-Driven Agentic Workflow | PASS | spec.md → plan.md → tasks.md pipeline followed |
| II. Zero Manual Coding | PASS | All code generated via Claude Code agents |
| III. Cloud-Native K8s-First | PASS | Helm charts, Dapr sidecars, Strimzi CRDs — K8s-native |
| IV. Event-Driven Loosely Coupled | PASS | Core feature: Kafka events, independent consumers |
| V. Infrastructure Abstraction via Dapr | PASS | All Pub/Sub via Dapr HTTP API, no direct Kafka client |
| VI. Production-Grade Deployment | PASS | Health checks, structured logging, resource limits planned |

**Post-Phase-1 re-check**: All principles remain satisfied. No violations detected.

## Project Structure

### Documentation (this feature)

```text
specs/007-event-driven-tasks/
├── plan.md              # This file
├── research.md          # Phase 0: 6 research decisions (R1–R6)
├── data-model.md        # Phase 1: 3 entities (TaskEvent, AuditRecord, ProcessedEvent)
├── quickstart.md        # Phase 1: Local deployment guide
├── contracts/
│   ├── event-schema.md  # TaskEvent JSON schema v1
│   ├── consumer-api.md  # Consumer HTTP endpoints and Dapr subscription
│   └── dapr-components.md # Pub/Sub component, Strimzi CRDs, resiliency
└── tasks.md             # Phase 2 output (/sp.tasks command - NOT created by /sp.plan)
```

### Source Code (repository root)

```text
backend/
├── app/
│   ├── models/
│   │   └── task.py          # Existing Task model (unchanged)
│   ├── services/
│   │   ├── task.py          # Modified: add event publishing after commit
│   │   └── event_publisher.py  # New: Dapr Pub/Sub HTTP client
│   ├── schemas/
│   │   └── events.py        # New: TaskEvent Pydantic models
│   ├── api/
│   │   ├── tasks.py         # Existing (unchanged)
│   │   └── auth.py          # Existing (unchanged)
│   ├── config.py            # Modified: add DAPR_HTTP_PORT, DAPR_PUBSUB_NAME
│   └── main.py              # Existing (unchanged)
└── tests/
    ├── unit/
    │   ├── test_event_publisher.py  # New: publisher unit tests
    │   └── test_event_schemas.py    # New: schema validation tests
    └── integration/
        └── test_event_flow.py       # New: end-to-end event tests

services/
├── audit-consumer/
│   ├── app/
│   │   ├── main.py          # FastAPI app with /dapr/subscribe and /events/task-events
│   │   ├── models.py        # AuditRecord, ProcessedEvent SQLModel models
│   │   ├── database.py      # DB engine and session (shared Neon DB)
│   │   ├── config.py        # Consumer-specific settings
│   │   └── handler.py       # Event processing logic with idempotency
│   ├── Dockerfile           # Multi-stage Python build
│   ├── requirements.txt
│   └── tests/
│       └── test_handler.py  # Idempotency and audit record tests
│
└── notification-consumer/
    ├── app/
    │   ├── main.py          # FastAPI app with /dapr/subscribe and /events/task-events
    │   ├── models.py        # ProcessedEvent SQLModel model
    │   ├── database.py      # DB engine and session
    │   ├── config.py        # Consumer-specific settings
    │   └── handler.py       # Event logging with idempotency (placeholder for Spec-8)
    ├── Dockerfile           # Multi-stage Python build
    ├── requirements.txt
    └── tests/
        └── test_handler.py  # Idempotency and logging tests

todo-chat-bot/                # Existing Helm chart — extended
├── templates/
│   ├── audit-consumer-deployment.yaml    # New
│   ├── audit-consumer-service.yaml       # New
│   ├── notification-consumer-deployment.yaml  # New
│   ├── notification-consumer-service.yaml     # New
│   ├── dapr-pubsub-component.yaml        # New
│   ├── dapr-resiliency.yaml              # New
│   └── kafka-topic.yaml                  # New (Strimzi CRD)
└── values.yaml              # Extended with consumer + Dapr + Kafka config
```

**Structure Decision**: Web application structure (Option 2 extended). The existing
`backend/` and `frontend/` are preserved. Two new consumer services are added under
`services/` as independent FastAPI applications. The Helm chart is extended with
consumer deployments, Dapr components, and Strimzi CRDs.

## Key Design Decisions

### D1: Event Publishing Location

Events are published in the service layer (`backend/app/services/task.py`) immediately
after `session.commit()`, not in the API layer. This ensures MCP tool mutations also
produce events (same service functions are called by both REST API and MCP tools).

**Reference**: `backend/app/services/task.py:12-31` (create_task),
`backend/app/services/task.py:65-87` (update_task),
`backend/app/services/task.py:90-108` (delete_task),
`backend/app/services/task.py:111-132` (toggle_task)

### D2: Shared Database for Consumers

Both consumers connect to the same Neon PostgreSQL database (separate tables).
This avoids provisioning additional databases for v1. The `processed_event` table
is shared by both consumers, distinguished by the `consumer_name` column.

### D3: No Outbox Pattern in v1

Post-commit fire-and-forget publishing accepts a small window of potential event
loss (DB committed but publish fails). This is logged and accepted for v1.
The outbox pattern is deferred to v1.1 (see research.md R3).

### D4: Consumer Independence

Each consumer is a separate Kubernetes Deployment with its own Dapr sidecar,
consumer group, and scaling. Stopping or crashing one consumer has zero impact
on the other or on the backend API.

## Complexity Tracking

No constitution violations. All complexity is justified by the spec requirements.

| Addition | Justification |
|----------|---------------|
| 2 new services (audit, notification) | Required by FR-006, FR-007; independent consumers |
| 3 new DB tables | AuditRecord (FR-006), ProcessedEvent (FR-009), minimal schema |
| Strimzi + Dapr infrastructure | Required by FR-003, FR-010, FR-014 |

## Artifacts Generated

| Artifact | Path | Status |
|----------|------|--------|
| Research decisions (R1–R6) | [research.md](./research.md) | Complete |
| Data model (3 entities) | [data-model.md](./data-model.md) | Complete |
| Event schema contract | [contracts/event-schema.md](./contracts/event-schema.md) | Complete |
| Consumer API contract | [contracts/consumer-api.md](./contracts/consumer-api.md) | Complete |
| Dapr component contract | [contracts/dapr-components.md](./contracts/dapr-components.md) | Complete |
| Quickstart guide | [quickstart.md](./quickstart.md) | Complete |

## Next Steps

1. Run `/sp.tasks` to generate implementation tasks from this plan
2. Tasks should follow the order: schemas → publisher → backend integration →
   audit consumer → notification consumer → Helm templates → integration tests
3. Each task must be independently testable per constitution principle I
