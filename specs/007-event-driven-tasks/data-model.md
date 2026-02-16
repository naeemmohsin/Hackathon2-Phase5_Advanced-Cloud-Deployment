# Data Model: Event-Driven Task Architecture

**Feature**: 007-event-driven-tasks
**Date**: 2026-02-14

## Existing Entities (unchanged)

### Task

Source: `backend/app/models/task.py`

| Field | Type | Constraints |
|-------|------|-------------|
| id | UUID | PK, auto-generated |
| title | string | max 500 chars |
| is_completed | boolean | default false |
| owner_id | UUID | FK → user.id, indexed |
| created_at | datetime | auto UTC |
| updated_at | datetime | auto UTC |

## New Entities

### TaskEvent (published to Kafka, not persisted by producer)

This is the JSON event payload published to the `task-events` topic.
It is not stored in a database table by the producer — it flows through
Kafka and is consumed by downstream services.

| Field | Type | Description |
|-------|------|-------------|
| event_id | UUID | Unique identifier for this event |
| event_type | string | One of: TaskCreated, TaskUpdated, TaskCompleted, TaskDeleted |
| event_version | string | Schema version, always "v1" |
| timestamp | string | UTC ISO 8601 (e.g., "2026-02-14T10:30:00.000Z") |
| source | string | Producing service identifier (e.g., "todo-backend") |
| user_id | string | UUID of the user who performed the action |
| task_id | string | UUID of the affected task |
| payload | object | Task data snapshot (see below) |

**Payload structure** (task data snapshot at time of event):

| Field | Type | Present in |
|-------|------|-----------|
| title | string | Created, Updated, Completed |
| is_completed | boolean | Created, Updated, Completed |
| created_at | string | Created, Updated, Completed |
| updated_at | string | Created, Updated, Completed |

For TaskDeleted, the payload contains only `task_id` and `user_id` (the task
data is no longer available after deletion).

**Validation rules**:
- event_id: Must be a valid UUID v4
- event_type: Must be one of the 4 defined types
- event_version: Must be "v1"
- timestamp: Must be valid ISO 8601 UTC
- user_id, task_id: Must be valid UUIDs

---

### AuditRecord (new database table)

Persisted by the Audit Log Service. Immutable — no UPDATE or DELETE operations
permitted.

| Field | Type | Constraints |
|-------|------|-------------|
| id | UUID | PK, auto-generated |
| event_id | UUID | Unique, not null (from TaskEvent) |
| event_type | string | Not null, max 50 |
| event_version | string | Not null, max 10 |
| user_id | UUID | Not null, indexed |
| task_id | UUID | Not null, indexed |
| event_timestamp | datetime | Not null (from TaskEvent timestamp) |
| event_payload | JSON | Not null (full TaskEvent as JSON) |
| received_at | datetime | Not null, auto UTC (when consumer received it) |

**Unique constraint**: `event_id` (prevents duplicate audit records)

**Indexes**:
- `user_id` — Query audit history per user
- `task_id` — Query audit history per task
- `event_type` — Filter by event type
- `received_at` — Time-range queries

**Immutability enforcement**: No UPDATE or DELETE operations are implemented
in the service layer. The model does not expose mutation methods.

---

### ProcessedEvent (new database table)

Used by consumers (audit and notification) for idempotency checking.

| Field | Type | Constraints |
|-------|------|-------------|
| id | UUID | PK, auto-generated |
| event_id | UUID | Not null |
| consumer_name | string | Not null, max 100 |
| processed_at | datetime | Not null, auto UTC |

**Unique constraint**: `(event_id, consumer_name)` — ensures each event
is processed exactly once per consumer.

**Index**: `processed_at` — for cleanup of old records.

---

## Entity Relationships

```
Task (existing)
  │
  │ mutation (create/update/complete/delete)
  ▼
TaskEvent (JSON, published to Kafka via Dapr)
  │
  │ consumed by
  ├──▶ AuditRecord (persisted by audit-consumer)
  │
  └──▶ ProcessedEvent (dedup tracking, used by both consumers)
```

## State Transitions

### Task → Event mapping

| Task Operation | Event Type | Trigger |
|---------------|-----------|---------|
| create_task() → commit | TaskCreated | After db.commit() |
| update_task() → commit | TaskUpdated | After db.commit() |
| toggle_task() → commit | TaskCompleted | After db.commit() |
| delete_task() → commit | TaskDeleted | After db.commit() |

### Event → Consumer flow

```
TaskEvent published
  │
  ├─ Check ProcessedEvent table
  │   ├─ Already processed → skip (log info)
  │   └─ Not processed → continue
  │
  ├─ Process event (audit: write record, notification: log)
  │
  └─ Insert ProcessedEvent record → commit
```
