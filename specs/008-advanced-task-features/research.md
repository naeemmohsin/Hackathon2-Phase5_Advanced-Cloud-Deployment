# Research: Advanced Task Features

**Feature**: 008-advanced-task-features
**Date**: 2026-02-14

## R1: Priority Representation in the Database

**Decision**: Use a string enum column with values "low", "medium", "high"
stored directly on the Task table.

**Rationale**: SQLModel supports Python enums mapped to string columns. A
string enum is human-readable in the database, compatible with JSON
serialization in event payloads, and easy to extend (e.g., "critical") without
a migration. The existing Task model uses simple column types — an enum column
is consistent. An integer-based priority would require mapping logic at every
API boundary.

**Alternatives considered**:
- Integer column (1=Low, 2=Medium, 3=High) — Efficient for sorting but requires
  mapping at API/event boundaries. Less readable in DB queries.
- Separate Priority table with FK — Overengineered for 3 static values.

---

## R2: Tag Storage and Many-to-Many Relationship

**Decision**: Create a `Tag` table (id, name, owner_id) with a `TaskTag` join
table (task_id, tag_id). Tags are scoped per user via owner_id. The unique
constraint on (name, owner_id) prevents duplicate tag names per user.

**Rationale**: A dedicated Tag table with a join table is the standard
relational pattern for many-to-many relationships. SQLModel/SQLAlchemy provides
native `Relationship` support for this pattern. Scoping tags per user via
owner_id ensures user isolation (FR-003). The join table enables efficient
queries for "find all tasks with tag X" and "find all tags for task Y".

**Alternatives considered**:
- JSON array on Task — No referential integrity, no efficient filtering,
  no tag reuse across tasks.
- PostgreSQL array column — Better than JSON but still lacks FK integrity
  and makes tag management (rename, delete) difficult.

---

## R3: Reminder Scheduling Mechanism

**Decision**: Use a lightweight polling approach with a dedicated
`reminder-scheduler` service that periodically queries for tasks with
reminder_time <= now() and reminder_fired = false. On match, emit a
ReminderTriggered event to the "reminders" topic via Dapr Pub/Sub, then
mark the reminder as fired.

**Rationale**: Dapr Jobs API is the preferred approach per the spec and
constitution, but it requires Dapr 1.13+ with the Jobs alpha API enabled.
For v1, a polling service is simpler to implement, test, and debug. The
service queries the database every 30 seconds (configurable), processes
unfired reminders, and publishes events. This is stateless (database is the
source of truth) and horizontally safe (a DB-level lock or
`reminder_fired` flag prevents duplicate firing).

**Alternatives considered**:
- Dapr Jobs API — Preferred long-term but alpha-quality, requires per-task
  job registration/cancellation, and adds Dapr version dependency. Migrate
  to this when Jobs API reaches stable.
- Background thread in backend — Couples scheduling to the API service,
  making horizontal scaling unsafe (multiple instances = duplicate reminders).
- Celery/Redis — Adds two new infrastructure dependencies (Redis, Celery
  worker) for a simple scheduling problem.

**Migration path**: When Dapr Jobs API is stable, replace the polling loop
with per-task job registration. The ReminderTriggered event schema and
"reminders" topic remain unchanged.

---

## R4: Recurring Task Generation Strategy

**Decision**: Implement recurrence logic directly in the `toggle_task()`
service function. When a task with a recurrence_rule is toggled to completed,
the service creates a new task with the next due date, inherits priority/tags/
recurrence_rule, commits, and publishes a TaskCreated event. This is
synchronous within the same DB transaction as the toggle.

**Rationale**: Generating the next occurrence in the service layer (not a
separate consumer) ensures the new task is visible to the user immediately
after completing the current one. Using a separate event consumer would
introduce latency and potential consistency issues (user completes task →
waits for new occurrence to appear). The spec requires the new task within
2 seconds (SC-007) — synchronous creation guarantees this.

**Alternatives considered**:
- Event-driven recurrence consumer — Subscribes to TaskCompleted events and
  generates next occurrence. More decoupled but adds latency, requires a new
  service, and creates a visibility gap where the user has completed a task
  but the next occurrence hasn't appeared yet.
- Database trigger — Not portable, breaks the Dapr/service abstraction.

**Idempotency**: The `toggle_task()` function generates a new occurrence
only when toggling from incomplete → complete (not complete → incomplete).
The generated task has a unique ID, so re-processing is naturally idempotent.

---

## R5: Event Schema Evolution (v1 → v1 with additive fields)

**Decision**: Extend the existing TaskEventPayload to include new optional
fields: priority, tags, description, due_date, reminder_time, recurrence_rule.
Keep event_version as "v1" — additive fields are backward-compatible per the
schema evolution rules in Spec-7.

**Rationale**: Spec-7's event schema contract specifies additive-only
evolution: new fields may be added, existing fields MUST NOT be removed or
renamed. Consumers MUST ignore unknown fields. Adding optional fields to the
existing v1 payload maintains backward compatibility with the audit-consumer
and notification-consumer from Spec-7 — they will simply ignore the new
fields.

**Alternatives considered**:
- Bump to v2 — Unnecessary for additive changes. Would require consumer
  updates for no benefit.
- Separate event types (TaskPriorityChanged, TaskTagsUpdated) — Over-
  granular. The snapshot-based payload approach from Spec-7 already captures
  the full task state at each event.

---

## R6: Full-Text Search Implementation

**Decision**: Use PostgreSQL ILIKE operator for case-insensitive substring
matching on title and description fields. No external search engine.

**Rationale**: The spec explicitly states full-text search uses database-level
substring matching (Assumptions section). ILIKE is simple, requires no
additional infrastructure, and performs well for the target scale (1000 tasks
per user, SC-003). PostgreSQL also supports `tsvector`/`tsquery` for more
advanced full-text search if needed in the future.

**Alternatives considered**:
- PostgreSQL tsvector/tsquery — More powerful (stemming, ranking) but adds
  complexity for v1 requirements (simple substring match is sufficient).
- Elasticsearch/Meilisearch — Adds infrastructure dependency; overkill for
  the current scale.

---

## R7: Filter and Sort Query Architecture

**Decision**: Implement filtering and sorting as query parameters on the
existing `GET /tasks` endpoint. Build dynamic SQLModel queries using
conditional `.where()` and `.order_by()` clauses based on provided parameters.

**Rationale**: Adding query parameters to the existing list endpoint is the
simplest approach — no new endpoints needed. SQLModel/SQLAlchemy's query
builder naturally supports dynamic filter composition. Filters are AND-combined
per the spec. Sorting uses `.order_by()` with direction based on the `sort_dir`
parameter.

**Alternatives considered**:
- Separate `/tasks/search` endpoint — Unnecessary fragmentation. The existing
  list endpoint can handle both unfiltered and filtered queries.
- GraphQL — Adds a new API paradigm for a single query use case. Overkill.

---

## R8: Reminder Cancellation Strategy

**Decision**: Use a `reminder_fired` boolean flag on the Task model. When a
task with a pending reminder is completed or deleted, set `reminder_fired=True`
before committing. The reminder-scheduler service checks this flag and skips
fired reminders.

**Rationale**: A boolean flag is the simplest cancellation mechanism that works
with the polling approach (R3). The scheduler queries
`reminder_time <= now() AND reminder_fired = false AND is_completed = false`.
When a task is completed or deleted, `reminder_fired` is set to True, which
prevents the scheduler from emitting a reminder event.

**Alternatives considered**:
- Delete the reminder_time field — Loses the data; user can't see when the
  reminder was originally set.
- Separate cancellation queue — Overcomplicated for a simple flag check.
