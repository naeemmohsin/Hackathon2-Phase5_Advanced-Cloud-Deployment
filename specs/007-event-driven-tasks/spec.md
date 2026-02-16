# Feature Specification: Event-Driven Task Architecture

**Feature Branch**: `007-event-driven-tasks`
**Created**: 2026-02-14
**Status**: Draft
**Input**: User description: "Spec-7: Event-Driven Task Architecture (Kafka + Dapr Pub/Sub)"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Task Mutations Emit Domain Events (Priority: P1)

When a user creates, updates, completes, or deletes a task through the existing
API or AI chatbot, the system automatically publishes a structured domain event
to the task-events topic. The user does not interact with events directly — the
system guarantees that every successful task mutation produces a corresponding
event without any change to the user-facing API behavior.

**Why this priority**: This is the foundational capability. Without event
publishing, no downstream consumer can function. It transforms the monolithic
task service into an event-producing service.

**Independent Test**: Create a task via the API, then verify that a
TaskCreated event with the correct schema appears on the task-events topic
within 200ms.

**Acceptance Scenarios**:

1. **Given** a user creates a new task via POST /tasks, **When** the task is
   persisted to the database, **Then** a TaskCreated event is published to the
   task-events topic containing the task ID, user ID, title, timestamps, and
   completion status.

2. **Given** a user updates a task's title, **When** the update is committed,
   **Then** a TaskUpdated event is published containing the updated task data
   snapshot.

3. **Given** a user completes (toggles) a task, **When** the status change is
   committed, **Then** a TaskCompleted event is published with the current
   completion state.

4. **Given** a user deletes a task, **When** the deletion is committed,
   **Then** a TaskDeleted event is published containing the task ID and user ID
   of the deleted task.

5. **Given** a task mutation fails (e.g., invalid input, not found), **When**
   no database commit occurs, **Then** no event is published.

---

### User Story 2 - Audit Log Service Persists Event History (Priority: P2)

An audit log consumer subscribes to the task-events topic and persists every
received event as an immutable audit record. Operations teams can query the
audit log to see the complete history of task mutations for any user.

**Why this priority**: Audit logging is the primary consumer that validates the
entire event pipeline is working. It provides traceability and compliance value
immediately.

**Independent Test**: Trigger a task creation, then query the audit log table
and verify an immutable record exists with the correct event type, user ID,
task ID, and timestamp.

**Acceptance Scenarios**:

1. **Given** a TaskCreated event is published, **When** the audit consumer
   receives it, **Then** an immutable audit record is persisted with event
   type, event ID, user ID, task ID, timestamp, and full event payload.

2. **Given** the same event is delivered twice (duplicate), **When** the audit
   consumer checks the event ID, **Then** the duplicate is ignored and no
   second record is created.

3. **Given** the audit consumer is temporarily down, **When** it recovers,
   **Then** it processes all missed events from the topic without data loss.

4. **Given** an audit record is written, **When** any system component attempts
   to modify or delete it, **Then** the operation is rejected — audit records
   are append-only and immutable.

---

### User Story 3 - Notification Trigger Service Receives Events (Priority: P3)

A notification trigger consumer subscribes to the task-events topic and
receives events asynchronously for future notification and reminder workflows.
In this version (v1), the service logs received events and prepares the
integration point — actual notification delivery is out of scope (Spec-8).

**Why this priority**: This validates that multiple independent consumers can
subscribe to the same topic without interference, proving the decoupled
architecture pattern works.

**Independent Test**: Trigger a task completion, then verify the notification
service logged the received TaskCompleted event with correct metadata.

**Acceptance Scenarios**:

1. **Given** a task event is published, **When** the notification consumer
   receives it, **Then** it logs the event type, task ID, and user ID for
   future notification processing.

2. **Given** the notification consumer and audit consumer both subscribe to
   task-events, **When** an event is published, **Then** both consumers receive
   the event independently without blocking each other.

3. **Given** the notification consumer receives a duplicate event, **When** it
   checks the event ID, **Then** the duplicate is silently skipped.

---

### User Story 4 - Local Deployment Validation (Priority: P4)

The complete event pipeline is deployable and testable on a local Minikube
cluster with Kafka and Dapr. An operator can deploy the system, trigger task
actions, and observe events flowing through the pipeline end-to-end.

**Why this priority**: Validates the full infrastructure stack works locally
before cloud deployment (Spec-9). Without this, there is no way to develop
or test the event-driven architecture.

**Independent Test**: Deploy to Minikube, create a task via the API, and verify
that the audit log table contains the corresponding event record.

**Acceptance Scenarios**:

1. **Given** Kafka is running in Minikube via Strimzi or Redpanda, **When** the
   task-events topic is created, **Then** the topic is accessible via the Dapr
   Pub/Sub component.

2. **Given** all services are deployed with Dapr sidecars, **When** a user
   creates a task, **Then** the event flows: API → producer (via Dapr) →
   Kafka → consumer (via Dapr) → audit log record.

3. **Given** the full stack is running, **When** multiple task operations
   are performed, **Then** all corresponding events appear in the audit log
   with correct ordering per user.

---

### Edge Cases

- What happens when the Dapr sidecar is unavailable during event publish?
  The task mutation succeeds (DB committed) but the event fails to publish.
  The system MUST log the failure and NOT roll back the task mutation.
- What happens when a consumer receives a malformed event?
  The consumer MUST log the error and skip the message without crashing.
- What happens when Kafka is down but the API receives requests?
  Task CRUD operations MUST continue to work. Event publishing failures
  are logged but do not block the user-facing API.
- What happens when a consumer restarts mid-processing?
  The consumer MUST resume from its last committed offset, potentially
  reprocessing the last message — which is handled by idempotency checks.
- What happens when two task mutations occur rapidly for the same task?
  Events are published in commit order. Consumers receive events in
  partition order (keyed by user ID), preserving per-user ordering.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST publish a structured domain event to the task-events
  topic after every successful task mutation (create, update, complete, delete).
- **FR-002**: Events MUST be published after the database commit succeeds —
  never before, and never on failed mutations.
- **FR-003**: Event publishing MUST use the Dapr Pub/Sub abstraction — no
  direct Kafka client library in application code.
- **FR-004**: Each event MUST contain: event_id (UUID), event_type,
  event_version, timestamp (UTC ISO 8601), user_id, task_id, and payload
  (task data snapshot).
- **FR-005**: Event schema MUST be versioned starting at v1 — future schema
  changes follow additive-only evolution (new fields only, never remove or
  rename existing fields).
- **FR-006**: The Audit Log Service MUST subscribe to task-events and persist
  every event as an immutable, append-only record.
- **FR-007**: The Notification Trigger Service MUST subscribe to task-events
  and log received events for future notification processing.
- **FR-008**: Both consumers MUST be idempotent — duplicate event_ids are
  detected and silently skipped.
- **FR-009**: Consumer idempotency MUST be implemented via a processed events
  tracking mechanism that records processed event IDs per consumer.
- **FR-010**: All services (backend, audit consumer, notification consumer)
  MUST run with Dapr sidecars — no hardcoded broker addresses in code.
- **FR-011**: Failed event processing MUST retry with bounded attempts before
  logging the failure. Dead-letter queue strategy is optional for v1.
- **FR-012**: All event operations (publish, receive, process, skip, fail)
  MUST be logged with structured log entries.
- **FR-013**: Task API endpoints MUST continue to function normally even when
  event publishing fails — event failures are non-blocking to the user.
- **FR-014**: The system MUST be deployable on Minikube with Kafka (Strimzi or
  Redpanda) and Dapr for local end-to-end validation.

### Key Entities

- **TaskEvent**: A domain event representing a task mutation. Contains event
  metadata (ID, type, version, timestamp) and a snapshot of the task data at
  the time of the event. Published to the task-events topic via Dapr Pub/Sub.
- **AuditRecord**: An immutable log entry persisted by the Audit Log Service.
  Contains the full event payload, event metadata, and a received timestamp.
  Cannot be modified or deleted after creation.
- **ProcessedEvent**: A tracking record used by consumers for idempotency.
  Stores the event ID and consumer name to detect and skip duplicate events.

### Assumptions

- The existing task API endpoints and AI chatbot behavior remain unchanged —
  event publishing is an additive, non-breaking enhancement to the service layer.
- Dapr is available as a sidecar on all services in the deployment environment.
- Kafka (or a Kafka-compatible broker) is available in the deployment cluster.
- Event publishing latency target of < 200ms applies to local Minikube only;
  cloud latency targets will be defined in Spec-9.
- The notification trigger service is a placeholder in v1 — it logs events but
  does not send actual notifications (that is Spec-8 scope).
- Dead-letter queue (DLQ) is optional for v1; will be formalized in a follow-up.
- All 4 event types (TaskCreated, TaskUpdated, TaskCompleted, TaskDeleted)
  share the same base schema with different event_type values.

### Out of Scope

- Cloud deployment to AKS/GKE/OKE (covered in Spec-9)
- Reminder scheduling logic and notification delivery (covered in Spec-8)
- Advanced event sourcing or CQRS patterns
- Multi-region event replication
- Event replay tooling or admin dashboard

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Every task mutation (create, update, complete, delete) produces
  a corresponding event on the task-events topic within 200ms of the database
  commit (measured locally on Minikube).
- **SC-002**: The Audit Log Service successfully persists 100% of published
  events as immutable audit records under normal operating conditions.
- **SC-003**: Duplicate events delivered to any consumer are detected and
  skipped — zero duplicate audit records created when the same event ID is
  delivered twice.
- **SC-004**: Task API response times remain within 50ms of pre-event-publishing
  baseline — event publishing does not degrade user-facing performance.
- **SC-005**: Both consumers (audit and notification) operate independently —
  stopping one consumer does not affect the other or the task API.
- **SC-006**: The full event pipeline (publish → topic → consume → persist)
  is demonstrable end-to-end on a local Minikube deployment.
- **SC-007**: Event schema contains all required fields and passes validation
  against the defined v1 schema for all 4 event types.
