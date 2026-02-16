# Research: Event-Driven Task Architecture

**Feature**: 007-event-driven-tasks
**Date**: 2026-02-14

## R1: Dapr Pub/Sub vs Direct Kafka Client

**Decision**: Use Dapr Pub/Sub HTTP API for all event publishing and consuming.

**Rationale**: Dapr provides a sidecar-based abstraction over Kafka that
eliminates direct Kafka client dependencies from application code. The Dapr
HTTP API (`POST /v1.0/publish/{pubsubname}/{topic}`) is a simple REST call.
Consumer subscription is configured declaratively via Dapr subscription YAML,
and events are delivered to the consumer's HTTP endpoint by the sidecar.

**Alternatives considered**:
- `kafka-python` or `confluent-kafka` — Requires direct broker configuration,
  connection pooling, and client-side serialization. Creates vendor lock-in.
- `aiokafka` — Async Kafka client, but still requires direct broker addresses
  and Kafka-specific code in the application.

**Key API**:
- Publish: `POST http://localhost:3500/v1.0/publish/todo-pubsub/task-events`
- Subscribe: Dapr delivers events to `POST /events/task-events` on the consumer

---

## R2: Event Schema Format

**Decision**: Use a simplified CloudEvents-inspired JSON schema with a flat
structure optimized for Dapr Pub/Sub compatibility.

**Rationale**: Full CloudEvents v1.0 requires specific HTTP headers and
content-type handling that adds complexity for v1. A simplified JSON envelope
containing the same core fields (event_id, type, version, timestamp, source)
provides the same semantic value without the transport complexity. The schema
is forward-compatible — it can be upgraded to full CloudEvents later by adding
the `specversion` field.

**Alternatives considered**:
- Full CloudEvents v1.0 — More standard but adds complexity for v1 scope.
- Avro/Protobuf — Requires schema registry infrastructure; overkill for v1.
- Raw JSON without envelope — No versioning, no metadata, poor debuggability.

---

## R3: Post-Commit Event Publishing Strategy

**Decision**: Publish events synchronously via HTTP after DB commit, with
fire-and-forget error handling (log on failure, never block the API response).

**Rationale**: The spec requires events to be published after successful DB
commit (FR-002) and that event failures do not block the API (FR-013). A
synchronous HTTP call to the Dapr sidecar (localhost) after `session.commit()`
achieves both: the DB is committed before the publish call, and a try/except
around the publish ensures failures are logged but not propagated to the user.

**Alternatives considered**:
- Transactional outbox pattern — More reliable but requires an outbox table,
  a polling/CDC mechanism, and adds significant complexity. Deferred to v1.1.
- Background task queue (Celery/asyncio) — Adds infrastructure and doesn't
  guarantee ordering. Unnecessary for v1.
- Database triggers — Not portable and breaks the Dapr abstraction layer.

**Trade-off**: There is a small window where the DB commits but the event
fails to publish (sidecar down, network issue). For v1, this is accepted
and logged. The outbox pattern can be added in v1.1 for guaranteed delivery.

---

## R4: Consumer Idempotency Strategy

**Decision**: Use a `processed_event` database table with a unique constraint
on `(event_id, consumer_name)` to detect and skip duplicates.

**Rationale**: Kafka guarantees at-least-once delivery, so consumers may
receive duplicates (rebalance, retry). A database-backed dedup table with
a unique constraint is simple, reliable, and works with the existing Neon
PostgreSQL infrastructure. The dedup check and business logic execute in the
same transaction, ensuring atomicity.

**Alternatives considered**:
- In-memory set — Lost on restart, not suitable for production.
- Redis dedup — Adds a new dependency; overkill for v1 consumer volume.
- Kafka consumer offset-only — Doesn't handle rebalance-induced duplicates.

---

## R5: Kafka Deployment on Minikube

**Decision**: Use Strimzi Kafka operator for Minikube deployment (single-node,
ephemeral storage).

**Rationale**: Strimzi is the standard Kubernetes-native Kafka operator. It
provides CRDs for Kafka clusters and topics, integrates well with Helm, and
the existing cloud-architect agent already has Strimzi configurations defined.
Single-node ephemeral mode is appropriate for local development.

**Alternatives considered**:
- Redpanda — Lighter weight but less ecosystem tooling on K8s.
- Docker Compose Kafka — Doesn't validate K8s deployment patterns.
- Confluent Platform — Heavy, requires license for production features.

---

## R6: Consumer Service Architecture

**Decision**: Each consumer is a lightweight FastAPI application with a Dapr
subscription endpoint, deployed as an independent Kubernetes pod with a Dapr
sidecar.

**Rationale**: FastAPI provides a consistent framework with the existing
backend. Dapr subscriptions are configured as YAML files that route topic
events to HTTP endpoints on the consumer. Each consumer has its own
Dockerfile, Helm template, and database connection for the processed_event
and audit_record tables.

**Alternatives considered**:
- Flask — Less async support, fewer features than FastAPI.
- Raw HTTP server — No validation, no OpenAPI, more boilerplate.
- Dapr SDK Python — Adds a dependency; raw HTTP is simpler for v1.
