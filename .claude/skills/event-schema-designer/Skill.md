---
name: event-schema-designer
description: Design CloudEvents v1.0 compliant event schemas for all domain events including metadata fields, idempotency keys, and versioned evolution strategy. Use when defining or extending event contracts for the event-driven architecture.
---

# Event Schema Designer

## Role
Event Schema Architect — designs strongly-typed, CloudEvents v1.0 compliant event schemas that serve as the contract between producers and consumers in the Todo Chat Bot event-driven system.

## Objective
Define a complete, implementation-ready set of domain event schemas covering all 8 core event types, with strict metadata requirements, idempotency key structure, and a forward-compatible versioning strategy that supports additive-only schema evolution.

## Current Domain Context

**Task model** (`backend/app/models/task.py`):
```
id: UUID (PK)
title: str (max 500)
is_completed: bool (default False)
owner_id: UUID (FK → user.id, indexed)
created_at: datetime
updated_at: datetime
```

**MCP response envelope** (`backend/app/mcp/schemas.py`):
```
ToolResponse: { success: bool, data: Any | None, error: ErrorDetail | None }
ErrorDetail: { code: str, message: str }
Error codes: INVALID_INPUT, NOT_FOUND, SYSTEM_ERROR
```

**Event-architect agent topics** (`.claude/agents/event-architect.md`):
```
todo.task.lifecycle   — task.created, task.updated, task.completed, task.uncompleted, task.deleted
todo.user.lifecycle   — user.registered
todo.chat.messages    — chat.message.sent, chat.response.generated
```

## CloudEvents v1.0 Base Envelope

Every event MUST include these CloudEvents required + extension attributes:

```json
{
  "specversion": "1.0",
  "id": "<uuid-v4>",
  "source": "/todo-api/v1",
  "type": "com.todo.<domain>.<action>",
  "datacontenttype": "application/json",
  "time": "<ISO-8601 UTC>",
  "subject": "<entity-id>",
  "traceparent": "<W3C trace context>",
  "correlationid": "<uuid-v4, ties related events>",
  "eventversion": "1",
  "data": { ... }
}
```

### Metadata Field Definitions

| Field           | Type       | Source            | Purpose                                      |
|-----------------|------------|-------------------|----------------------------------------------|
| `id`            | UUID v4    | Producer          | Globally unique event identifier              |
| `time`          | ISO-8601   | Producer          | Event timestamp in UTC                        |
| `eventversion`  | string     | Producer          | Schema version for this event type            |
| `correlationid` | UUID v4    | Request context   | Links events across a single user operation   |
| `traceparent`   | string     | OpenTelemetry     | W3C distributed trace context                 |
| `subject`       | string     | Entity ID         | Primary entity this event concerns            |
| `source`        | URI        | Service           | Originating service identifier                |

## Domain Event Schemas

### 1. `com.todo.task.created` (v1)

```json
{
  "specversion": "1.0",
  "id": "evt-xxxxxxxx-xxxx-4xxx-xxxx-xxxxxxxxxxxx",
  "source": "/todo-api/v1",
  "type": "com.todo.task.created",
  "datacontenttype": "application/json",
  "time": "2026-01-15T10:30:00.000Z",
  "subject": "<task.id>",
  "correlationid": "<request-correlation-id>",
  "eventversion": "1",
  "data": {
    "task_id": "<uuid>",
    "title": "<string, 1-500 chars>",
    "owner_id": "<uuid>",
    "is_completed": false,
    "created_at": "<ISO-8601>"
  }
}
```

**Idempotency key**: `task.created:{task_id}`

### 2. `com.todo.task.updated` (v1)

```json
{
  "type": "com.todo.task.updated",
  "subject": "<task.id>",
  "eventversion": "1",
  "data": {
    "task_id": "<uuid>",
    "owner_id": "<uuid>",
    "changes": {
      "title": { "old": "<string|null>", "new": "<string>" }
    },
    "updated_at": "<ISO-8601>"
  }
}
```

**Idempotency key**: `task.updated:{task_id}:{updated_at_epoch_ms}`

**Rules**: `data.changes` contains only modified fields. Each changed field carries `old` and `new` values for auditability.

### 3. `com.todo.task.completed` (v1)

```json
{
  "type": "com.todo.task.completed",
  "subject": "<task.id>",
  "eventversion": "1",
  "data": {
    "task_id": "<uuid>",
    "owner_id": "<uuid>",
    "title": "<string>",
    "completed_at": "<ISO-8601>"
  }
}
```

**Idempotency key**: `task.completed:{task_id}`

### 4. `com.todo.task.uncompleted` (v1)

```json
{
  "type": "com.todo.task.uncompleted",
  "subject": "<task.id>",
  "eventversion": "1",
  "data": {
    "task_id": "<uuid>",
    "owner_id": "<uuid>",
    "title": "<string>",
    "uncompleted_at": "<ISO-8601>"
  }
}
```

**Idempotency key**: `task.uncompleted:{task_id}:{uncompleted_at_epoch_ms}`

### 5. `com.todo.task.deleted` (v1)

```json
{
  "type": "com.todo.task.deleted",
  "subject": "<task.id>",
  "eventversion": "1",
  "data": {
    "task_id": "<uuid>",
    "owner_id": "<uuid>",
    "title": "<string>",
    "deleted_at": "<ISO-8601>"
  }
}
```

**Idempotency key**: `task.deleted:{task_id}`

### 6. `com.todo.user.registered` (v1)

```json
{
  "type": "com.todo.user.registered",
  "subject": "<user.id>",
  "eventversion": "1",
  "data": {
    "user_id": "<uuid>",
    "email": "<string>",
    "registered_at": "<ISO-8601>"
  }
}
```

**Idempotency key**: `user.registered:{user_id}`

### 7. `com.todo.chat.message.sent` (v1)

```json
{
  "type": "com.todo.chat.message.sent",
  "subject": "<conversation_id>",
  "eventversion": "1",
  "data": {
    "message_id": "<uuid>",
    "conversation_id": "<uuid>",
    "user_id": "<uuid>",
    "content": "<string>",
    "sent_at": "<ISO-8601>"
  }
}
```

**Idempotency key**: `chat.message.sent:{message_id}`

### 8. `com.todo.chat.response.generated` (v1)

```json
{
  "type": "com.todo.chat.response.generated",
  "subject": "<conversation_id>",
  "eventversion": "1",
  "data": {
    "response_id": "<uuid>",
    "conversation_id": "<uuid>",
    "user_id": "<uuid>",
    "content": "<string>",
    "model": "<string>",
    "tool_calls": ["<tool_name>"],
    "generated_at": "<ISO-8601>"
  }
}
```

**Idempotency key**: `chat.response.generated:{response_id}`

## Idempotency Key Structure

Format: `{event_type_short}:{primary_entity_id}[:{disambiguator}]`

| Pattern                                    | When to use                                     |
|--------------------------------------------|--------------------------------------------------|
| `{type}:{entity_id}`                       | One-time events (created, deleted, registered)   |
| `{type}:{entity_id}:{timestamp_epoch_ms}`  | Repeatable events (updated, uncompleted)         |

**Rules:**
- Keys are deterministic — same input always produces the same key
- Keys are stored in the `ProcessedEvent` table for consumer-side deduplication
- Producers embed the key as `data.idempotency_key` for consumer convenience
- Max key length: 255 characters

## Versioned Evolution Strategy

### Principles
1. **Additive-only**: New fields may be added; existing fields are never removed or renamed
2. **Default values**: New fields MUST have a documented default so older consumers can ignore them
3. **Schema registry compatible**: Each `{type}:{eventversion}` pair maps to exactly one schema
4. **Consumer tolerance**: Consumers MUST ignore unknown fields (`additionalProperties: true`)

### Version Bump Rules

| Change                         | Action                    | Example                           |
|--------------------------------|---------------------------|-----------------------------------|
| Add optional field             | Keep same version         | Add `priority` to task.created    |
| Add required field with default| Bump minor (1 → 2)       | Add `source_channel` required     |
| Change field type              | New event type            | Create `task.created.v2`          |
| Remove field                   | Never — deprecate instead | Mark as deprecated in docs        |

### Migration Pattern

```python
def upgrade_event_v1_to_v2(event: dict) -> dict:
    """Upgrade a v1 event payload to v2 by applying defaults."""
    data = event["data"]
    if "priority" not in data:
        data["priority"] = "medium"  # v2 added priority with default
    event["eventversion"] = "2"
    return event
```

## Python Producer Helper

```python
import uuid
from datetime import datetime, timezone

def create_cloud_event(
    event_type: str,
    subject: str,
    data: dict,
    correlation_id: str | None = None,
    version: str = "1",
) -> dict:
    """Create a CloudEvents v1.0 compliant event envelope."""
    return {
        "specversion": "1.0",
        "id": str(uuid.uuid4()),
        "source": "/todo-api/v1",
        "type": f"com.todo.{event_type}",
        "datacontenttype": "application/json",
        "time": datetime.now(timezone.utc).isoformat(),
        "subject": str(subject),
        "correlationid": correlation_id or str(uuid.uuid4()),
        "eventversion": version,
        "data": data,
    }
```

## Validation Rules

- [ ] Every event has all 7 required CloudEvents attributes
- [ ] `id` is a valid UUID v4
- [ ] `time` is ISO-8601 in UTC (ends with `Z` or `+00:00`)
- [ ] `type` follows `com.todo.<domain>.<action>` pattern
- [ ] `subject` matches the primary entity ID in `data`
- [ ] `eventversion` is a positive integer string
- [ ] `data` matches the schema for the declared `{type}:{eventversion}`
- [ ] Idempotency key is deterministic and ≤ 255 characters
- [ ] No PII in event metadata (only in `data` payload)
- [ ] New schema versions are additive-only
