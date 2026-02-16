# Contract: Reminder Scheduler Service

**Feature**: 008-advanced-task-features
**Date**: 2026-02-14
**Service**: reminder-scheduler

## Overview

A lightweight polling service that periodically checks for tasks with
pending reminders and publishes ReminderTriggered events to the
"reminders" Dapr Pub/Sub topic.

## Polling Behavior

- **Interval**: 30 seconds (configurable via `POLL_INTERVAL_SECONDS`)
- **Query**: `SELECT * FROM task WHERE reminder_time <= now() AND reminder_fired = false AND is_completed = false`
- **Per match**: Publish ReminderTriggered event, then set `reminder_fired = true`
- **Commit**: After each reminder is processed (not batch)

## Idempotency

- The `reminder_fired` flag prevents duplicate firing across polling cycles
- If the service crashes after publishing but before setting `reminder_fired`,
  the next cycle will re-publish — consumers on the "reminders" topic MUST
  be idempotent (deduplicate by event_id or task_id + timestamp)

## Health Endpoint

```
GET /health → 200 OK {"status": "healthy", "last_poll": "ISO 8601"}
```

## Configuration

| Env Var | Default | Description |
|---------|---------|-------------|
| `DATABASE_URL` | — | Neon PostgreSQL connection string |
| `DAPR_HTTP_PORT` | 3500 | Dapr sidecar HTTP port |
| `DAPR_PUBSUB_NAME` | todo-pubsub | Pub/Sub component name |
| `POLL_INTERVAL_SECONDS` | 30 | Polling interval |
| `APP_PORT` | 8003 | Service HTTP port |

## Deployment

- Runs as a single-replica Deployment (not horizontally scaled)
- Dapr sidecar enabled for Pub/Sub access
- Direct database access for reminder queries
- No external HTTP endpoints except /health
