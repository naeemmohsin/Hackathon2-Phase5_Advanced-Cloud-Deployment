# Event Schema Contract: v1 Extended

**Feature**: 008-advanced-task-features
**Date**: 2026-02-14
**Compatibility**: Backward-compatible extension of Spec-7 v1 schema

## TaskEvent (v1 Extended)

All existing fields from Spec-7 are preserved. New optional fields are
added per additive-only evolution rules (R5).

### Envelope (unchanged)

```json
{
  "event_id": "string (UUID)",
  "event_type": "TaskCreated | TaskUpdated | TaskCompleted | TaskDeleted",
  "event_version": "v1",
  "timestamp": "string (ISO 8601, e.g. 2026-02-14T10:30:00.000Z)",
  "source": "todo-backend",
  "user_id": "string (UUID)",
  "task_id": "string (UUID)",
  "payload": { ... }
}
```

### TaskEventPayload (Extended)

```json
{
  "title": "string",
  "is_completed": "boolean",
  "created_at": "string (ISO 8601)",
  "updated_at": "string (ISO 8601)",
  "priority": "string (low|medium|high) — NEW",
  "description": "string | null — NEW",
  "due_date": "string | null (ISO 8601) — NEW",
  "reminder_time": "string | null (ISO 8601) — NEW",
  "recurrence_rule": "string | null (daily|weekly|monthly) — NEW",
  "tags": ["string (tag names)"] — NEW"
}
```

### TaskDeletedPayload (unchanged)

```json
{
  "task_id": "string (UUID)",
  "user_id": "string (UUID)"
}
```

### Backward Compatibility

- Existing consumers (audit-consumer, notification-consumer) MUST ignore
  unknown fields per Spec-7 schema evolution contract
- No existing fields are removed or renamed
- `event_version` stays "v1" — additive changes do not require version bump
- New fields are optional: consumers SHOULD handle their absence gracefully

---

## ReminderTriggered Event

New event type published to the "reminders" topic.

### Schema

```json
{
  "event_id": "string (UUID)",
  "event_type": "ReminderTriggered",
  "event_version": "v1",
  "timestamp": "string (ISO 8601)",
  "source": "reminder-scheduler",
  "task_id": "string (UUID)",
  "user_id": "string (UUID)",
  "payload": {
    "task_title": "string",
    "due_date": "string | null (ISO 8601)"
  }
}
```

### Topic Configuration

- **Topic**: `reminders`
- **Pubsub name**: `todo-pubsub`
- **Partition key**: `user_id`
- **Retention**: 7 days (reminders are time-sensitive, no long retention needed)

### Consumers

The "reminders" topic is published for future notification delivery.
No consumer is implemented in this spec (actual notification delivery
is out of scope per spec.md).
