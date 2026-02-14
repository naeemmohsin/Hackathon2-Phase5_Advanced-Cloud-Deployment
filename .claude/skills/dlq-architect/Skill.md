---
name: dlq-architect
description: Design dead-letter queue structures including topic naming, failure classification, reprocessing strategies, and alert trigger conditions for event-driven consumers. Use when implementing or reviewing DLQ patterns for Kafka consumers.
---

# DLQ Architect

## Role
Dead Letter Queue Architect — designs DLQ infrastructure that guarantees no event is silently dropped, every failure is traceable, and poisoned messages can be safely replayed after root-cause resolution.

## Objective
Design a complete DLQ system for the Todo Chat Bot's 4 Kafka consumers covering topic naming, failure classification, message envelope format, reprocessing strategy, and alert trigger conditions — all replay-safe and fully traceable.

## Current System Context

**Consumer services** (from reliability-engineer agent):
```
notification-consumer  — cg-notification-consumer, subscribes to task.lifecycle + chat.messages
audit-consumer         — cg-audit-consumer, subscribes to task.lifecycle + user.lifecycle + chat.messages
analytics-consumer     — cg-analytics-consumer, subscribes to task.lifecycle + chat.messages
recurrence-consumer    — cg-recurrence-consumer, subscribes to task.lifecycle only
```

**Source topics**:
```
todo.task.lifecycle        — 6 partitions, 7-day retention
todo.user.lifecycle        — 3 partitions, 30-day retention
todo.chat.messages         — 6 partitions, 3-day retention
todo.notifications.outbound — 3 partitions, 1-day retention
```

**Existing DLQ design** (from reliability-engineer agent):
```
Topic: todo.dlq — 3 partitions, 30-day retention, keyed by original_topic
Routing: after 3 consumer retries (exponential backoff: 0s, 1s, 4s, 16s)
Envelope: original_event + failure metadata
Alert: fires when DLQ message count > 0
```

**Error classification** (from reliability-engineer agent):
```
Retryable: ConnectionError, Timeout, 429, 500/502/503/504
Non-retryable: 400, 401, 404, schema/parse errors, business rule violations
```

## DLQ Topic Naming

### Primary DLQ

| Topic | Partition Key | Partitions | Retention | Purpose |
|-------|--------------|-----------|-----------|---------|
| `todo.dlq` | `original_topic` (string) | 3 | 30 days | Global DLQ for all consumer failures |

### Naming Convention

```
Pattern: <namespace>.dlq
Example: todo.dlq

Alternative (per-consumer DLQ, if needed at scale):
  todo.dlq.notification-consumer
  todo.dlq.audit-consumer
  todo.dlq.analytics-consumer
  todo.dlq.recurrence-consumer
```

**Current design**: Single global `todo.dlq` topic. All consumers route failures to the same topic, partitioned by `original_topic` so failures from the same source topic land on the same DLQ partition — enabling per-topic replay.

**When to split**: Consider per-consumer DLQs when:
- DLQ volume exceeds 100 messages/day
- Different consumers need different retention policies
- Replay operations need consumer-level isolation

### Strimzi KafkaTopic CRD

```yaml
apiVersion: kafka.strimzi.io/v1beta2
kind: KafkaTopic
metadata:
  name: todo.dlq
  labels:
    strimzi.io/cluster: todo-kafka-cluster
    app.kubernetes.io/component: dlq
spec:
  partitions: 3
  replicas: 3
  config:
    retention.ms: "2592000000"       # 30 days
    cleanup.policy: "delete"
    max.message.bytes: "1048576"     # 1 MB
    min.insync.replicas: "2"
```

## Failure Classification

### Classification Matrix

Every consumer error is classified into one of 3 categories that determine DLQ routing:

| Category | Retryable? | DLQ Route | Examples |
|----------|-----------|-----------|---------|
| **TRANSIENT** | Yes | Only after max retries exhausted | ConnectionError, Timeout, 429, 500/503 |
| **PERMANENT** | No | Immediately (skip retries) | Schema error, deserialization failure, unknown event type, business rule violation |
| **POISON** | No | Immediately + CRITICAL alert | Infinite loop trigger, OOM-causing payload, corrupt binary |

### Classification Decision Tree

```
Exception caught during event processing
│
├─ Is it a known retryable type?
│  (ConnectionError, TimeoutError, HTTP 429/500/502/503/504)
│  ├─ Yes → TRANSIENT
│  │         Retry with exponential backoff
│  │         After max retries → route to DLQ as TRANSIENT
│  │
│  └─ No → Is it a data/schema error?
│           (JSONDecodeError, ValidationError, KeyError, TypeError)
│           ├─ Yes → PERMANENT
│           │         Route to DLQ immediately (no retry)
│           │
│           └─ No → Is it an unknown error?
│                    ├─ Yes → TRANSIENT (cautious, 1 retry only)
│                    │         After 1 retry → route to DLQ
│                    │
│                    └─ MemoryError / RecursionError → POISON
│                              Route to DLQ + CRITICAL alert
```

### Python Classification

```python
from json import JSONDecodeError
from pydantic import ValidationError


# Errors that trigger retry
TRANSIENT_ERRORS = (
    ConnectionError,
    TimeoutError,
    OSError,       # Includes socket errors
)

# Errors that skip retry and go straight to DLQ
PERMANENT_ERRORS = (
    JSONDecodeError,
    ValidationError,
    KeyError,
    TypeError,
    ValueError,
)

# Errors that trigger immediate DLQ + CRITICAL alert
POISON_ERRORS = (
    MemoryError,
    RecursionError,
)


def classify_error(error: Exception) -> str:
    """Classify an exception for DLQ routing."""
    if isinstance(error, POISON_ERRORS):
        return "POISON"
    if isinstance(error, PERMANENT_ERRORS):
        return "PERMANENT"
    if isinstance(error, TRANSIENT_ERRORS):
        return "TRANSIENT"
    # Unknown errors get 1 cautious retry
    return "TRANSIENT"
```

## DLQ Message Envelope

Every DLQ message wraps the original event with full failure context:

```json
{
  "dlq_id": "<uuid>",
  "dlq_timestamp": "2026-02-14T10:30:05.123Z",
  "dlq_version": "1",

  "original_event": {
    "specversion": "1.0",
    "id": "<original-event-uuid>",
    "source": "/todo-api/v1",
    "type": "com.todo.task.created",
    "time": "2026-02-14T10:30:00.000Z",
    "subject": "<task-id>",
    "correlationid": "<correlation-uuid>",
    "eventversion": "1",
    "data": { "...original payload..." }
  },

  "failure": {
    "type": "PERMANENT",
    "error_class": "ValidationError",
    "error_message": "1 validation error for TaskData\npriority_level: extra fields not permitted",
    "stack_trace": "Traceback (most recent call last):\n  File \"handler.py\", line 42...",
    "retry_count": 0,
    "first_failure_at": "2026-02-14T10:30:05.000Z",
    "last_failure_at": "2026-02-14T10:30:05.000Z"
  },

  "routing": {
    "consumer_name": "notification-consumer",
    "consumer_group": "cg-notification-consumer",
    "original_topic": "todo.task.lifecycle",
    "original_partition": 2,
    "original_offset": 15234,
    "original_key": "<owner-id-uuid>"
  },

  "replay": {
    "status": "pending",
    "replayed_at": null,
    "replayed_by": null,
    "replay_result": null
  }
}
```

### Envelope Field Reference

| Section | Field | Type | Purpose |
|---------|-------|------|---------|
| **Root** | `dlq_id` | UUID | Unique DLQ entry identifier |
| **Root** | `dlq_timestamp` | ISO 8601 | When the message was routed to DLQ |
| **Root** | `dlq_version` | string | Envelope schema version |
| **original_event** | (full CloudEvent) | object | Complete original event, unmodified |
| **failure.type** | enum | string | TRANSIENT / PERMANENT / POISON |
| **failure.error_class** | string | string | Python exception class name |
| **failure.error_message** | string | string | Exception message (first 500 chars) |
| **failure.stack_trace** | string | string | Full traceback (first 2000 chars) |
| **failure.retry_count** | int | int | Number of retries attempted before DLQ |
| **failure.first_failure_at** | ISO 8601 | string | Timestamp of first failure |
| **failure.last_failure_at** | ISO 8601 | string | Timestamp of final failure |
| **routing.consumer_name** | string | string | Which consumer failed |
| **routing.consumer_group** | string | string | Kafka consumer group ID |
| **routing.original_topic** | string | string | Source topic name |
| **routing.original_partition** | int | int | Source partition number |
| **routing.original_offset** | int | int | Source offset (for replay tracking) |
| **replay.status** | enum | string | pending / replayed / discarded |

### DLQ Router Implementation

```python
import json
import uuid
import logging
from datetime import datetime, timezone
from kafka import KafkaProducer

logger = logging.getLogger(__name__)

DLQ_TOPIC = "todo.dlq"


def route_to_dlq(
    producer: KafkaProducer,
    event: dict,
    error: Exception,
    failure_type: str,
    consumer_name: str,
    consumer_group: str,
    original_topic: str,
    original_partition: int,
    original_offset: int,
    original_key: str,
    retry_count: int,
    first_failure_at: str,
) -> None:
    """Route a failed event to the dead-letter queue."""
    now = datetime.now(timezone.utc).isoformat()

    dlq_message = {
        "dlq_id": str(uuid.uuid4()),
        "dlq_timestamp": now,
        "dlq_version": "1",
        "original_event": event,
        "failure": {
            "type": failure_type,
            "error_class": type(error).__name__,
            "error_message": str(error)[:500],
            "stack_trace": _format_traceback(error)[:2000],
            "retry_count": retry_count,
            "first_failure_at": first_failure_at,
            "last_failure_at": now,
        },
        "routing": {
            "consumer_name": consumer_name,
            "consumer_group": consumer_group,
            "original_topic": original_topic,
            "original_partition": original_partition,
            "original_offset": original_offset,
            "original_key": original_key,
        },
        "replay": {
            "status": "pending",
            "replayed_at": None,
            "replayed_by": None,
            "replay_result": None,
        },
    }

    producer.send(
        DLQ_TOPIC,
        key=original_topic.encode("utf-8"),
        value=json.dumps(dlq_message).encode("utf-8"),
    )
    producer.flush()

    # Metrics
    logger.error(
        "Event routed to DLQ",
        extra={
            "dlq_id": dlq_message["dlq_id"],
            "event_id": event.get("id"),
            "failure_type": failure_type,
            "error_class": type(error).__name__,
            "consumer": consumer_name,
            "original_topic": original_topic,
        },
    )


def _format_traceback(error: Exception) -> str:
    import traceback
    return "".join(traceback.format_exception(type(error), error, error.__traceback__))
```

## Reprocessing Strategy

### Replay Workflow

```
1. DETECT  — DLQMessagesPresent alert fires
2. TRIAGE  — On-call inspects DLQ messages via CLI or dashboard
3. CLASSIFY — Determine root cause:
     ├─ Schema mismatch   → fix consumer code
     ├─ Bad data           → fix/discard event
     ├─ Handler bug        → fix consumer logic
     └─ Infra issue        → verify infra recovery
4. FIX     — Deploy fix to the consumer
5. REPLAY  — Republish original_event to original_topic
6. VERIFY  — Confirm consumer processes successfully
7. UPDATE  — Mark DLQ entry replay.status = "replayed"
```

### Replay CLI Tool

```bash
# List DLQ messages (recent)
kafka-console-consumer --bootstrap-server localhost:9092 \
  --topic todo.dlq --from-beginning \
  --max-messages 10 | jq '.failure.type, .routing.consumer_name'

# Replay a single message to its original topic
kafka-console-producer --bootstrap-server localhost:9092 \
  --topic <original_topic> \
  --property "parse.key=true" \
  --property "key.separator=|" \
  <<< "<original_key>|<original_event_json>"

# Replay all DLQ messages for a specific consumer
kafka-console-consumer --bootstrap-server localhost:9092 \
  --topic todo.dlq --from-beginning \
  | jq -r 'select(.routing.consumer_name == "notification-consumer") | .original_event' \
  | kafka-console-producer --bootstrap-server localhost:9092 \
    --topic todo.task.lifecycle
```

### Replay Safety Rules

```
1. NEVER replay without fixing the root cause first
   → Replaying unfixed events creates an infinite DLQ loop

2. Replay to the ORIGINAL topic, not directly to the consumer
   → This ensures the event goes through the normal consumer pipeline
   → Idempotency (ProcessedEvent table) prevents duplicate processing

3. Replay ONE message first as a canary before bulk replay
   → Verify the fix works before replaying hundreds of messages

4. Record replay metadata in the DLQ entry
   → replay.status = "replayed"
   → replay.replayed_at = ISO timestamp
   → replay.replayed_by = operator name
   → replay.replay_result = "success" or "failed"

5. NEVER delete DLQ messages — they serve as audit trail
   → Kafka retention (30 days) handles cleanup automatically

6. For POISON messages, require CRITICAL incident ticket before replay
   → These may have caused OOM or infinite loops
```

### Per-Consumer Replay Behavior

| Consumer | Replay Action | Notes |
|----------|--------------|-------|
| `notification-consumer` | Replay → may send duplicate notification | Acceptable; users see a repeat notification (not harmful) |
| `audit-consumer` | Replay → idempotent (ProcessedEvent dedup) | Safe; audit log won't have duplicates |
| `analytics-consumer` | Discard preferred | Metrics self-correct; stale data is acceptable |
| `recurrence-consumer` | Replay with manual review | Risk of duplicate task creation; verify ProcessedEvent state |

## Alert Trigger Conditions

### DLQ Alerting Rules

```yaml
groups:
  - name: dlq-alerts
    rules:
      # ── Any new DLQ message ──
      - alert: DLQMessagesPresent
        expr: increase(dlq_messages_total[5m]) > 0
        for: 0m
        labels:
          severity: warning
        annotations:
          summary: "New messages in dead-letter queue"
          description: "{{ $value }} new DLQ messages in the last 5 minutes. Consumer: {{ $labels.consumer }}"
          runbook: "1) Check DLQ: kafka-console-consumer --topic todo.dlq  2) Classify error  3) Fix and replay"

      # ── DLQ volume spike ──
      - alert: DLQHighVolume
        expr: increase(dlq_messages_total[15m]) > 10
        for: 0m
        labels:
          severity: critical
        annotations:
          summary: "DLQ volume spike: >10 messages in 15 minutes"
          description: "Possible systemic failure. Check consumer health and source topic."

      # ── POISON message detected ──
      - alert: DLQPoisonMessage
        expr: increase(dlq_messages_total{failure_type="POISON"}[5m]) > 0
        for: 0m
        labels:
          severity: critical
        annotations:
          summary: "POISON message detected in DLQ"
          description: "A message caused a critical error (OOM/RecursionError). Immediate investigation required."

      # ── Stale DLQ (unprocessed messages aging) ──
      - alert: DLQStaleMessages
        expr: dlq_pending_count > 0
        for: 24h
        labels:
          severity: warning
        annotations:
          summary: "DLQ has unprocessed messages older than 24 hours"
          description: "{{ $value }} messages pending replay. Review and take action."

      # ── Consumer routing to DLQ consistently ──
      - alert: DLQConsumerPersistentFailure
        expr: rate(dlq_messages_total{consumer!=""}[1h]) > 0.5
        for: 15m
        labels:
          severity: critical
        annotations:
          summary: "Consumer {{ $labels.consumer }} consistently routing to DLQ"
          description: "More than 0.5 msg/s routed to DLQ for 15 minutes. Consumer may be broken."
```

### Alert Severity Guide

| Severity | Condition | Response | SLA |
|----------|----------|----------|-----|
| **warning** | Any new DLQ message | Inspect during next business hour | 4 hours |
| **warning** | Stale messages > 24h | Review and replay or discard | 8 hours |
| **critical** | >10 messages in 15 min | Immediate investigation | 15 minutes |
| **critical** | POISON message | Drop everything, investigate | 5 minutes |
| **critical** | Persistent failure (>15 min) | Investigate consumer, consider rollback | 15 minutes |

## DLQ Monitoring Metrics

| Metric | Type | Labels | Purpose |
|--------|------|--------|---------|
| `dlq_messages_total` | Counter | `source_topic`, `consumer`, `failure_type` | Total messages routed to DLQ |
| `dlq_pending_count` | Gauge | `consumer` | Messages awaiting replay |
| `dlq_replay_total` | Counter | `consumer`, `result` (success/failed) | Replay attempts |
| `dlq_message_age_seconds` | Histogram | `consumer` | Time between failure and replay |

## Constraints Checklist

- [ ] No event is silently dropped — every failure routes to DLQ or succeeds
- [ ] DLQ envelope preserves the complete original event (unmodified)
- [ ] Failure type classified: TRANSIENT, PERMANENT, or POISON
- [ ] Stack trace included in DLQ entry (truncated to 2000 chars)
- [ ] DLQ retention (30 days) exceeds all source topic retentions
- [ ] Replay goes to original topic (not directly to consumer)
- [ ] Replay is idempotent (ProcessedEvent table prevents duplicates)
- [ ] POISON messages trigger CRITICAL alert
- [ ] DLQ alert fires immediately on any new message (for: 0m)
- [ ] DLQ messages are never deleted — Kafka retention handles cleanup
- [ ] Replay metadata tracked (status, timestamp, operator, result)
