# Contract: Consumer Subscription APIs

**Feature**: 007-event-driven-tasks
**Date**: 2026-02-14
**Type**: HTTP endpoints exposed by consumer services for Dapr event delivery

## Overview

Dapr delivers events to consumers by calling HTTP endpoints on the consumer
service. Each consumer exposes two endpoints:

1. `GET /dapr/subscribe` — Returns subscription configuration
2. `POST /events/task-events` — Receives individual events

## Subscription Endpoint

### GET /dapr/subscribe

Called by Dapr sidecar on startup to discover subscriptions.

**Response** (`200 OK`):

```json
[
  {
    "pubsubname": "todo-pubsub",
    "topic": "task-events",
    "route": "/events/task-events"
  }
]
```

## Event Delivery Endpoint

### POST /events/task-events

Called by Dapr sidecar when a new event arrives on the `task-events` topic.

**Request body** (CloudEvents envelope from Dapr):

```json
{
  "id": "dapr-generated-id",
  "source": "todo-pubsub",
  "type": "com.dapr.event.sent",
  "specversion": "1.0",
  "datacontenttype": "application/json",
  "data": {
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
}
```

The `data` field contains the TaskEvent schema defined in
`contracts/event-schema.md`.

**Response codes**:

| Code | Meaning | Dapr behavior |
|------|---------|---------------|
| `200 OK` with `{"status": "SUCCESS"}` | Event processed successfully | Marks offset committed |
| `200 OK` with `{"status": "DROP"}` | Event intentionally skipped (duplicate) | Marks offset committed |
| `200 OK` with `{"status": "RETRY"}` | Transient failure, retry later | Dapr will redeliver |
| `404` or `5xx` | Consumer error | Dapr will retry per resiliency policy |

## Consumer Processing Flow

```
1. Receive POST /events/task-events
2. Extract data.event_id from the CloudEvents envelope
3. Check ProcessedEvent table for (event_id, consumer_name)
   ├── Found → return {"status": "DROP"} (duplicate)
   └── Not found → continue
4. Execute business logic:
   ├── Audit consumer: Insert AuditRecord
   └── Notification consumer: Log event for future processing
5. Insert ProcessedEvent record (event_id, consumer_name)
6. Commit transaction
7. Return {"status": "SUCCESS"}
```

## Audit Consumer Specifics

- **Service name**: `audit-consumer`
- **Consumer group**: `cg-audit`
- **Database tables**: `audit_record`, `processed_event`
- **Idempotency key**: `(event_id, "audit-consumer")`

### Health Endpoint

```
GET /health → {"status": "healthy", "consumer": "audit-consumer"}
```

## Notification Consumer Specifics

- **Service name**: `notification-consumer`
- **Consumer group**: `cg-notification`
- **Database tables**: `processed_event`
- **Idempotency key**: `(event_id, "notification-consumer")`
- **v1 behavior**: Log received events only (placeholder for Spec-8)

### Health Endpoint

```
GET /health → {"status": "healthy", "consumer": "notification-consumer"}
```

## Dapr Subscription YAML (declarative alternative)

Instead of programmatic subscription via GET /dapr/subscribe, a YAML
file can be used:

```yaml
apiVersion: dapr.io/v1alpha1
kind: Subscription
metadata:
  name: task-events-audit
spec:
  pubsubname: todo-pubsub
  topic: task-events
  route: /events/task-events
scopes:
  - audit-consumer
```

Both approaches are equivalent. The programmatic approach is used in
v1 for simplicity (no extra YAML files).
