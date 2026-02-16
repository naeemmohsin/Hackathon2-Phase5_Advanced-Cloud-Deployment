# Contract: TaskEvent Schema v1

**Feature**: 007-event-driven-tasks
**Date**: 2026-02-14
**Type**: Event schema (JSON payload published to Kafka via Dapr)

## Topic

- **Name**: `task-events`
- **Pub/Sub component**: `todo-pubsub`
- **Partition key**: `user_id` (ensures per-user ordering)

## Event Envelope

```json
{
  "event_id": "550e8400-e29b-41d4-a716-446655440000",
  "event_type": "TaskCreated",
  "event_version": "v1",
  "timestamp": "2026-02-14T10:30:00.000Z",
  "source": "todo-backend",
  "user_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "task_id": "b2c3d4e5-f6a7-8901-bcde-f12345678901",
  "payload": {
    "title": "Buy groceries",
    "is_completed": false,
    "created_at": "2026-02-14T10:30:00.000Z",
    "updated_at": "2026-02-14T10:30:00.000Z"
  }
}
```

## Field Definitions

| Field | Type | Required | Validation |
|-------|------|----------|------------|
| event_id | string (UUID v4) | Yes | Must be valid UUID v4 |
| event_type | string (enum) | Yes | One of: `TaskCreated`, `TaskUpdated`, `TaskCompleted`, `TaskDeleted` |
| event_version | string | Yes | Must be `"v1"` |
| timestamp | string (ISO 8601) | Yes | UTC, format `YYYY-MM-DDTHH:MM:SS.sssZ` |
| source | string | Yes | Must be `"todo-backend"` |
| user_id | string (UUID) | Yes | Must be valid UUID |
| task_id | string (UUID) | Yes | Must be valid UUID |
| payload | object | Yes | Structure varies by event_type (see below) |

## Payload by Event Type

### TaskCreated / TaskUpdated / TaskCompleted

```json
{
  "title": "string (max 500 chars)",
  "is_completed": "boolean",
  "created_at": "string (ISO 8601 UTC)",
  "updated_at": "string (ISO 8601 UTC)"
}
```

### TaskDeleted

```json
{
  "task_id": "string (UUID)",
  "user_id": "string (UUID)"
}
```

TaskDeleted payload is minimal because the task data is no longer
available after deletion.

## Schema Evolution Rules

1. **Additive only**: New fields may be added to the payload; existing
   fields MUST NOT be removed or renamed.
2. **Version bump**: Breaking changes require a new `event_version`
   (e.g., `"v2"`) and a new topic or routing rule.
3. **Consumer tolerance**: Consumers MUST ignore unknown fields
   (forward compatibility).
4. **Default values**: New optional fields MUST have documented defaults
   so older consumers are unaffected.

## Publish API (Dapr)

```
POST http://localhost:3500/v1.0/publish/todo-pubsub/task-events
Content-Type: application/json

{
  "event_id": "...",
  "event_type": "TaskCreated",
  ...
}
```

**Response**: `204 No Content` on success.

**Error handling**: On non-2xx response or network error, log the
failure and continue — never block the API response.
