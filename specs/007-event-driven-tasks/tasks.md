# Tasks: Event-Driven Task Architecture

**Input**: Design documents from `/specs/007-event-driven-tasks/`
**Prerequisites**: plan.md (required), spec.md (required), research.md, data-model.md, contracts/

**Tests**: Not explicitly requested in the feature specification. Test tasks are omitted.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3, US4)
- Exact file paths included in all descriptions

## Path Conventions

- **Backend (existing)**: `backend/app/`
- **Audit consumer (new)**: `services/audit-consumer/app/`
- **Notification consumer (new)**: `services/notification-consumer/app/`
- **Helm chart (existing)**: `todo-chat-bot/`

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization — create service directories, install dependencies, configure settings

- [x] T001 Create consumer service directories: `services/audit-consumer/app/` and `services/notification-consumer/app/` with `__init__.py` files
- [x] T002 [P] Create `services/audit-consumer/requirements.txt` with fastapi, uvicorn, sqlmodel, psycopg2-binary, pydantic-settings
- [x] T003 [P] Create `services/notification-consumer/requirements.txt` with fastapi, uvicorn, sqlmodel, psycopg2-binary, pydantic-settings
- [x] T004 [P] Add `httpx` dependency to `backend/requirements.txt` for Dapr HTTP calls
- [x] T005 Add Dapr configuration settings to `backend/app/config.py`: `DAPR_HTTP_PORT` (default 3500), `DAPR_PUBSUB_NAME` (default "todo-pubsub"), `DAPR_PUBSUB_TOPIC` (default "task-events")

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Event schemas and publisher module — MUST be complete before any user story can be implemented

**CRITICAL**: No user story work can begin until this phase is complete

- [x] T006 Create TaskEvent Pydantic models in `backend/app/schemas/events.py` — define `TaskEventPayload`, `TaskDeletedPayload`, `TaskEvent` with fields: event_id (UUID4), event_type (Literal enum), event_version ("v1"), timestamp (ISO 8601), source ("todo-backend"), user_id, task_id, payload. Include `build_task_event()` factory function that creates a TaskEvent from a Task model and event_type string
- [x] T007 Create event publisher module in `backend/app/services/event_publisher.py` — implement `publish_event(event: TaskEvent)` that POSTs JSON to `http://localhost:{DAPR_HTTP_PORT}/v1.0/publish/{DAPR_PUBSUB_NAME}/{DAPR_PUBSUB_TOPIC}` using httpx. Wrap in try/except: log success at INFO, log failure at ERROR, never raise. Use structured logging with event_id, event_type, task_id fields
- [x] T008 Create shared ProcessedEvent SQLModel in `services/audit-consumer/app/models.py` — define `ProcessedEvent` table with fields: id (UUID PK), event_id (UUID), consumer_name (String max 100), processed_at (datetime UTC auto). Add UniqueConstraint on (event_id, consumer_name). Add Index on processed_at

**Checkpoint**: Foundation ready — event schema, publisher, and shared dedup model exist. User story implementation can now begin.

---

## Phase 3: User Story 1 — Task Mutations Emit Domain Events (Priority: P1) MVP

**Goal**: Every task mutation (create, update, complete, delete) publishes a structured TaskEvent to the `task-events` topic via Dapr Pub/Sub after DB commit.

**Independent Test**: Create a task via POST /tasks, verify backend logs show "Published TaskCreated event" with correct event_id, task_id, and user_id. Repeat for update, toggle, and delete.

**Acceptance**: FR-001, FR-002, FR-003, FR-004, FR-005, FR-012, FR-013 | SC-001, SC-004, SC-007

### Implementation for User Story 1

- [x] T009 [US1] Modify `create_task()` in `backend/app/services/task.py` — after `db.commit()` and `db.refresh(task)`, call `build_task_event(task, "TaskCreated", owner_id)` then `publish_event(event)`. Event publishing is fire-and-forget (try/except around publish only, not around DB commit)
- [x] T010 [US1] Modify `update_task()` in `backend/app/services/task.py` — after `db.commit()` and `db.refresh(task)`, build and publish a `TaskUpdated` event with updated task snapshot
- [x] T011 [US1] Modify `toggle_task()` in `backend/app/services/task.py` — after `db.commit()` and `db.refresh(task)`, build and publish a `TaskCompleted` event with current task snapshot
- [x] T012 [US1] Modify `delete_task()` in `backend/app/services/task.py` — before `db.delete(task)`, capture task_id and owner_id. After `db.commit()`, build and publish a `TaskDeleted` event with minimal payload (task_id, user_id only, per data-model.md)
- [x] T013 [US1] Add structured logging to `backend/app/services/event_publisher.py` — log at INFO: `{"action": "event_published", "event_id": "...", "event_type": "...", "task_id": "...", "user_id": "..."}`. Log at ERROR on failure: `{"action": "event_publish_failed", "event_id": "...", "error": "..."}`

**Checkpoint**: At this point, the backend publishes events for all 4 task mutations. Events are fire-and-forget — API behavior is unchanged. Verify by checking backend logs after task operations.

---

## Phase 4: User Story 2 — Audit Log Service Persists Event History (Priority: P2)

**Goal**: The audit-consumer service subscribes to `task-events`, persists every event as an immutable AuditRecord, and uses ProcessedEvent for idempotency.

**Independent Test**: Trigger a task creation, then query the `audit_record` table — verify an immutable record exists with correct event_type, user_id, task_id, timestamp, and full event payload.

**Acceptance**: FR-006, FR-008, FR-009, FR-011, FR-012 | SC-002, SC-003, SC-005

### Implementation for User Story 2

- [x] T014 [US2] Create AuditRecord SQLModel in `services/audit-consumer/app/models.py` — define table with fields: id (UUID PK), event_id (UUID, unique), event_type (String max 50), event_version (String max 10), user_id (UUID, indexed), task_id (UUID, indexed), event_timestamp (datetime), event_payload (JSON), received_at (datetime UTC auto). Add indexes on user_id, task_id, event_type, received_at. No update/delete methods
- [x] T015 [US2] Create database module in `services/audit-consumer/app/database.py` — SQLModel engine with `pool_pre_ping=True`, `get_session()` dependency, and `init_db()` that creates tables (audit_record, processed_event)
- [x] T016 [US2] Create config module in `services/audit-consumer/app/config.py` — Settings with `DATABASE_URL`, `CONSUMER_NAME` (default "audit-consumer"), `APP_PORT` (default 8001)
- [x] T017 [US2] Create event handler in `services/audit-consumer/app/handler.py` — implement `handle_task_event(event_data: dict, db: Session)` that: (1) extracts event_id from `data` field of CloudEvents envelope, (2) checks ProcessedEvent for (event_id, "audit-consumer"), (3) if duplicate returns `{"status": "DROP"}`, (4) if new: creates AuditRecord from event data, inserts ProcessedEvent record, commits transaction, returns `{"status": "SUCCESS"}`. On error: logs and returns `{"status": "RETRY"}`
- [x] T018 [US2] Create FastAPI app in `services/audit-consumer/app/main.py` — define app with: `GET /dapr/subscribe` returning `[{"pubsubname": "todo-pubsub", "topic": "task-events", "route": "/events/task-events"}]`, `POST /events/task-events` calling handler, `GET /health` returning `{"status": "healthy", "consumer": "audit-consumer"}`. Use lifespan to call `init_db()` on startup
- [x] T019 [US2] Create Dockerfile at `services/audit-consumer/Dockerfile` — multi-stage Python 3.11-slim build, copy requirements.txt and install, copy app/, expose port 8001, CMD uvicorn with host 0.0.0.0 and port 8001
- [x] T020 [US2] Add structured logging to `services/audit-consumer/app/handler.py` — log at INFO on successful processing: `{"action": "audit_record_created", "event_id": "...", "event_type": "..."}`. Log at INFO on duplicate skip: `{"action": "duplicate_event_skipped", "event_id": "..."}`. Log at ERROR on failure: `{"action": "event_processing_failed", "event_id": "...", "error": "..."}`

**Checkpoint**: Audit consumer service is complete and independently deployable. It subscribes to task-events, persists immutable audit records, and handles duplicates via ProcessedEvent. Verify by deploying and triggering a task mutation.

---

## Phase 5: User Story 3 — Notification Trigger Service Receives Events (Priority: P3)

**Goal**: The notification-consumer service subscribes to `task-events`, logs events for future notification processing (v1 placeholder for Spec-8), and uses ProcessedEvent for idempotency.

**Independent Test**: Trigger a task completion, verify the notification-consumer logs show the received TaskCompleted event with correct event_type, task_id, and user_id.

**Acceptance**: FR-007, FR-008, FR-009, FR-012 | SC-005

### Implementation for User Story 3

- [x] T021 [P] [US3] Create ProcessedEvent model in `services/notification-consumer/app/models.py` — same ProcessedEvent table definition as audit-consumer (id, event_id, consumer_name, processed_at with unique constraint)
- [x] T022 [P] [US3] Create database module in `services/notification-consumer/app/database.py` — SQLModel engine with `pool_pre_ping=True`, `get_session()`, and `init_db()` that creates processed_event table
- [x] T023 [P] [US3] Create config module in `services/notification-consumer/app/config.py` — Settings with `DATABASE_URL`, `CONSUMER_NAME` (default "notification-consumer"), `APP_PORT` (default 8002)
- [x] T024 [US3] Create event handler in `services/notification-consumer/app/handler.py` — implement `handle_task_event(event_data: dict, db: Session)` that: (1) extracts event_id from CloudEvents envelope, (2) checks ProcessedEvent for (event_id, "notification-consumer"), (3) if duplicate returns `{"status": "DROP"}`, (4) if new: logs event details at INFO level (`{"action": "notification_event_received", "event_type": "...", "task_id": "...", "user_id": "..."}`), inserts ProcessedEvent record, commits, returns `{"status": "SUCCESS"}`. Actual notification delivery is Spec-8 scope
- [x] T025 [US3] Create FastAPI app in `services/notification-consumer/app/main.py` — define app with: `GET /dapr/subscribe` returning `[{"pubsubname": "todo-pubsub", "topic": "task-events", "route": "/events/task-events"}]`, `POST /events/task-events` calling handler, `GET /health` returning `{"status": "healthy", "consumer": "notification-consumer"}`. Use lifespan to call `init_db()` on startup
- [x] T026 [US3] Create Dockerfile at `services/notification-consumer/Dockerfile` — multi-stage Python 3.11-slim build, copy requirements.txt and install, copy app/, expose port 8002, CMD uvicorn with host 0.0.0.0 and port 8002

**Checkpoint**: Notification consumer is complete and independently deployable. Both consumers subscribe to the same topic without interference. Verify by deploying alongside audit-consumer and confirming both receive events independently.

---

## Phase 6: User Story 4 — Local Deployment Validation (Priority: P4)

**Goal**: Deploy the complete event pipeline on Minikube with Kafka (Strimzi), Dapr, and all services. Validate end-to-end event flow.

**Independent Test**: Deploy to Minikube, create a task via the API, verify that the audit_record table contains the corresponding event record and both consumer logs show event processing.

**Acceptance**: FR-010, FR-014 | SC-006

### Implementation for User Story 4

- [x] T027 [US4] Create Dapr Pub/Sub component Helm template at `todo-chat-bot/templates/dapr-pubsub-component.yaml` — Dapr Component of type `pubsub.kafka` named `todo-pubsub` with brokers from `{{ .Values.kafka.brokers }}`, consumerGroup from values, authType "none" for Minikube, templated via Helm values
- [x] T028 [US4] Create Dapr resiliency policy Helm template at `todo-chat-bot/templates/dapr-resiliency.yaml` — Dapr Resiliency with constant retry (3 retries, 5s duration) and circuit breaker (trip after 3 consecutive failures, 30s timeout) targeting `todo-pubsub` component
- [x] T029 [US4] Create Strimzi KafkaTopic Helm template at `todo-chat-bot/templates/kafka-topic.yaml` — KafkaTopic CRD for `task-events` with 3 partitions, 1 replica, 7-day retention, conditional on `{{ .Values.kafka.createTopics }}`
- [x] T030 [P] [US4] Create audit-consumer Deployment Helm template at `todo-chat-bot/templates/audit-consumer-deployment.yaml` — Deployment with Dapr annotations (enabled, app-id "audit-consumer", app-port "8001", log-level "info"), image from values, DATABASE_URL from secret, liveness/readiness probes on /health, resource limits
- [x] T031 [P] [US4] Create audit-consumer Service Helm template at `todo-chat-bot/templates/audit-consumer-service.yaml` — ClusterIP service on port 8001
- [x] T032 [P] [US4] Create notification-consumer Deployment Helm template at `todo-chat-bot/templates/notification-consumer-deployment.yaml` — Deployment with Dapr annotations (enabled, app-id "notification-consumer", app-port "8002", log-level "info"), image from values, DATABASE_URL from secret, liveness/readiness probes on /health, resource limits
- [x] T033 [P] [US4] Create notification-consumer Service Helm template at `todo-chat-bot/templates/notification-consumer-service.yaml` — ClusterIP service on port 8002
- [x] T034 [US4] Update `todo-chat-bot/values.yaml` — add sections for: `kafka` (brokers, createTopics), `auditConsumer` (image, replicas, port, resources), `notificationConsumer` (image, replicas, port, resources), `dapr` (enabled, logLevel). Set Minikube defaults
- [x] T035 [US4] Add Dapr sidecar annotations to existing backend deployment at `todo-chat-bot/templates/backend-deployment.yaml` — add `dapr.io/enabled: "true"`, `dapr.io/app-id: "todo-backend"`, `dapr.io/app-port: "8000"`, `dapr.io/log-level: "info"`

**Checkpoint**: Full Helm chart is ready. Deploy to Minikube following `quickstart.md`, trigger task operations, and verify end-to-end event flow through backend → Kafka → both consumers.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Edge case handling, documentation, and validation across all user stories

- [x] T036 Add malformed event handling to `services/audit-consumer/app/handler.py` — validate incoming event data structure, return `{"status": "DROP"}` with ERROR log for events missing required fields (event_id, event_type, task_id, user_id)
- [x] T037 Add malformed event handling to `services/notification-consumer/app/handler.py` — same validation as T036
- [x] T038 [P] Update `backend/Dockerfile` to include `httpx` dependency (if not already in requirements install step)
- [x] T039 Validate Helm chart renders correctly by running `helm template todo-app ./todo-chat-bot` and verifying all 7 new templates render without errors
- [x] T040 Run end-to-end validation per `specs/007-event-driven-tasks/quickstart.md` — deploy to Minikube, create/update/toggle/delete tasks, verify audit_record table has 4 records with correct event types, verify both consumer logs show processing

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 (Setup)**: No dependencies — can start immediately
- **Phase 2 (Foundational)**: Depends on Phase 1 — creates schemas and publisher used by all stories
- **Phase 3 (US1 - Event Publishing)**: Depends on Phase 2 — uses event schemas and publisher
- **Phase 4 (US2 - Audit Consumer)**: Depends on Phase 2 — can start in parallel with US1
- **Phase 5 (US3 - Notification Consumer)**: Depends on Phase 2 — can start in parallel with US1 and US2
- **Phase 6 (US4 - Deployment)**: Depends on Phases 3, 4, 5 — needs all services built before Helm deployment
- **Phase 7 (Polish)**: Depends on Phases 3, 4, 5 — refines edge cases across all services

### User Story Dependencies

```
Phase 1 (Setup)
  └── Phase 2 (Foundational: schemas + publisher + dedup model)
        ├── US1 (T009-T013): Event publishing in backend
        ├── US2 (T014-T020): Audit consumer service [parallel with US1]
        └── US3 (T021-T026): Notification consumer service [parallel with US1, US2]
              └── US4 (T027-T035): Helm deployment [after US1+US2+US3]
                    └── Phase 7 (T036-T040): Polish [after US4]
```

- **US1 (P1)**: Can start after Phase 2 — no dependency on other stories
- **US2 (P2)**: Can start after Phase 2 — independently testable, parallel with US1
- **US3 (P3)**: Can start after Phase 2 — independently testable, parallel with US1 and US2
- **US4 (P4)**: Requires US1 + US2 + US3 complete — deployment validates the full pipeline

### Within Each User Story

- Models/schemas before services
- Services before app entrypoint (main.py)
- App entrypoint before Dockerfile
- Core implementation before logging/polish

### Parallel Opportunities

- **Phase 1**: T002, T003, T004 can run in parallel (different files)
- **Phase 2**: T006, T007, T008 are sequential (T007 depends on T006 schema, T008 is independent model)
- **US1**: T009–T012 can run in parallel (different functions in same file — careful, same file so sequential recommended)
- **US2**: T014, T015, T016 can run in parallel (different files); T017 depends on T014+T015
- **US3**: T021, T022, T023 can run in parallel (different files); T024 depends on T021+T022
- **US4**: T030, T031, T032, T033 can run in parallel (different Helm template files)
- **Cross-story**: US1, US2, US3 can all proceed in parallel after Phase 2

---

## Parallel Example: After Phase 2 Completes

```
# Launch US1, US2, US3 in parallel:

# US1 track (backend modifications):
Task T009: Modify create_task() in backend/app/services/task.py
Task T010: Modify update_task() in backend/app/services/task.py
Task T011: Modify toggle_task() in backend/app/services/task.py
Task T012: Modify delete_task() in backend/app/services/task.py

# US2 track (audit consumer — different directory):
Task T014: Create AuditRecord model in services/audit-consumer/app/models.py
Task T015: Create database module in services/audit-consumer/app/database.py
Task T016: Create config module in services/audit-consumer/app/config.py

# US3 track (notification consumer — different directory):
Task T021: Create ProcessedEvent model in services/notification-consumer/app/models.py
Task T022: Create database module in services/notification-consumer/app/database.py
Task T023: Create config module in services/notification-consumer/app/config.py
```

---

## Parallel Example: US4 Helm Templates

```
# Launch all independent Helm templates in parallel:
Task T030: Create audit-consumer-deployment.yaml
Task T031: Create audit-consumer-service.yaml
Task T032: Create notification-consumer-deployment.yaml
Task T033: Create notification-consumer-service.yaml
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup (T001–T005)
2. Complete Phase 2: Foundational (T006–T008)
3. Complete Phase 3: User Story 1 (T009–T013)
4. **STOP and VALIDATE**: Verify backend logs show event publishing for all 4 task mutations
5. Events published but no consumer yet — validates producer side independently

### Incremental Delivery

1. Setup + Foundational → Event schema and publisher ready
2. Add US1 → Backend publishes events → Validate logs (MVP!)
3. Add US2 → Audit consumer persists events → Validate audit_record table
4. Add US3 → Notification consumer logs events → Validate both consumers independent
5. Add US4 → Full Minikube deployment → End-to-end pipeline validation
6. Polish → Edge cases, malformed events, Helm validation

### Single Developer Strategy (Recommended)

Execute sequentially in priority order:
1. Phase 1 + Phase 2 → Foundation
2. US1 (P1) → Event publishing (backend changes)
3. US2 (P2) → Audit consumer (new service)
4. US3 (P3) → Notification consumer (new service)
5. US4 (P4) → Helm + Minikube deployment
6. Phase 7 → Polish and validate

---

## Summary

| Metric | Value |
|--------|-------|
| **Total tasks** | 40 |
| **Phase 1 (Setup)** | 5 tasks |
| **Phase 2 (Foundational)** | 3 tasks |
| **US1 — Event Publishing** | 5 tasks |
| **US2 — Audit Consumer** | 7 tasks |
| **US3 — Notification Consumer** | 6 tasks |
| **US4 — Deployment** | 9 tasks |
| **Phase 7 (Polish)** | 5 tasks |
| **Parallel opportunities** | US1/US2/US3 after Phase 2; Helm templates in US4 |
| **Suggested MVP scope** | Phase 1 + Phase 2 + US1 (13 tasks) |

## Notes

- [P] tasks = different files, no dependencies
- [USn] label maps task to specific user story for traceability
- Events are fire-and-forget (FR-013) — API never blocks on publish failure
- Both consumers share the same Neon PostgreSQL database (separate tables)
- ProcessedEvent model is defined independently in each consumer service (no shared code package in v1)
- Commit after each task or logical group
- Stop at any checkpoint to validate story independently
