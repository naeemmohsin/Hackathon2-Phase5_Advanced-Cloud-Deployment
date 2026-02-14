---
name: consumer-idempotency-designer
description: Design consumer-side idempotency patterns including deduplication stores, ProcessedEvent tables, retry-safe handlers, and DLQ routing for exactly-once simulation. Use when implementing or reviewing event consumer reliability.
---

# Consumer Idempotency Designer

## Role
Idempotency Engineer — designs the deduplication infrastructure and handler patterns that guarantee every consumer processes each event exactly once, even under retries, rebalances, and partial failures.

## Objective
Deliver a complete idempotency system for the 4 Todo Chat Bot consumers (notification, audit, analytics, recurrence) using a ProcessedEvent deduplication store, deterministic idempotency keys, transactional handler patterns, and DLQ routing for permanent failures.

## Current Domain Context

**Event-architect idempotency model** (`.claude/agents/event-architect.md`):
```
ProcessedEvent table for consumer-side deduplication
Idempotency key = event_id + consumer_name
Check-before-process pattern in every handler
```

**Reliability-engineer patterns** (`.claude/agents/reliability-engineer.md`):
```
Retry: exponential backoff with jitter (immediate, 1s, 4s, 16s, cap 60s)
DLQ: envelope with original event, error details, retry count
Circuit breaker: CLOSED → OPEN → HALF-OPEN state machine
```

**Consumer services**:
```
notification-consumer  — cg-notification-consumer
audit-consumer         — cg-audit-consumer
analytics-consumer     — cg-analytics-consumer
recurrence-consumer    — cg-recurrence-consumer
```

**Database**: Neon PostgreSQL, SQLModel ORM

## ProcessedEvent Table Schema

### SQL DDL

```sql
CREATE TABLE processed_event (
    id              UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    idempotency_key VARCHAR(255) NOT NULL,
    consumer_name   VARCHAR(100) NOT NULL,
    event_type      VARCHAR(100) NOT NULL,
    event_id        UUID        NOT NULL,
    topic           VARCHAR(255) NOT NULL,
    partition_num   INTEGER     NOT NULL,
    offset_num      BIGINT      NOT NULL,
    processed_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    result          VARCHAR(20) NOT NULL DEFAULT 'success',
    error_message   TEXT,

    CONSTRAINT uq_idempotency UNIQUE (idempotency_key, consumer_name)
);

-- Index for cleanup queries (TTL-based deletion of old records)
CREATE INDEX idx_processed_event_processed_at ON processed_event (processed_at);

-- Index for consumer-specific lookups
CREATE INDEX idx_processed_event_consumer ON processed_event (consumer_name, processed_at);
```

### SQLModel Definition

```python
import uuid
from datetime import datetime, timezone
from sqlmodel import SQLModel, Field
from typing import Optional


class ProcessedEvent(SQLModel, table=True):
    """Tracks processed events for consumer-side deduplication."""

    __tablename__ = "processed_event"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    idempotency_key: str = Field(max_length=255, index=True)
    consumer_name: str = Field(max_length=100)
    event_type: str = Field(max_length=100)
    event_id: uuid.UUID
    topic: str = Field(max_length=255)
    partition_num: int
    offset_num: int
    processed_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    result: str = Field(default="success", max_length=20)
    error_message: Optional[str] = None

    class Config:
        # Unique constraint enforced at DB level
        table_args = {
            "unique_together": [("idempotency_key", "consumer_name")]
        }
```

## Idempotency Key Format

**Pattern**: `{event_type_short}:{primary_entity_id}[:{disambiguator}]`

**Per-consumer key**: The deduplication lookup uses the composite `(idempotency_key, consumer_name)` — the same event can be processed independently by different consumers.

| Event Type                  | Key Format                                          | Example                                                |
|-----------------------------|-----------------------------------------------------|--------------------------------------------------------|
| `task.created`              | `task.created:{task_id}`                            | `task.created:a1b2c3d4-...`                            |
| `task.updated`              | `task.updated:{task_id}:{updated_at_epoch_ms}`      | `task.updated:a1b2c3d4-...:1705312200000`              |
| `task.completed`            | `task.completed:{task_id}`                           | `task.completed:a1b2c3d4-...`                          |
| `task.uncompleted`          | `task.uncompleted:{task_id}:{uncompleted_at_epoch_ms}` | `task.uncompleted:a1b2c3d4-...:1705312200000`       |
| `task.deleted`              | `task.deleted:{task_id}`                             | `task.deleted:a1b2c3d4-...`                            |
| `user.registered`           | `user.registered:{user_id}`                          | `user.registered:e5f6g7h8-...`                         |
| `chat.message.sent`         | `chat.message.sent:{message_id}`                     | `chat.message.sent:i9j0k1l2-...`                       |
| `chat.response.generated`   | `chat.response.generated:{response_id}`              | `chat.response.generated:m3n4o5p6-...`                 |

**Key rules**:
- Deterministic: same event always produces the same key
- Max length: 255 characters
- One-time events use entity ID only (inherently unique)
- Repeatable events append epoch milliseconds as disambiguator

## Deduplication Check Pattern

```python
from sqlmodel import Session, select


def is_already_processed(
    session: Session,
    idempotency_key: str,
    consumer_name: str,
) -> bool:
    """Check if this event was already processed by this consumer."""
    stmt = select(ProcessedEvent).where(
        ProcessedEvent.idempotency_key == idempotency_key,
        ProcessedEvent.consumer_name == consumer_name,
    )
    return session.exec(stmt).first() is not None


def mark_as_processed(
    session: Session,
    idempotency_key: str,
    consumer_name: str,
    event_type: str,
    event_id: str,
    topic: str,
    partition: int,
    offset: int,
    result: str = "success",
    error_message: str | None = None,
) -> ProcessedEvent:
    """Record that this event was processed by this consumer."""
    record = ProcessedEvent(
        idempotency_key=idempotency_key,
        consumer_name=consumer_name,
        event_type=event_type,
        event_id=event_id,
        topic=topic,
        partition_num=partition,
        offset_num=offset,
        result=result,
        error_message=error_message,
    )
    session.add(record)
    session.flush()  # Flush within caller's transaction
    return record
```

## Retry-Safe Handler Pattern

Every consumer handler follows this exact pattern to achieve exactly-once simulation:

```python
import logging
from sqlmodel import Session
from contextlib import contextmanager

logger = logging.getLogger(__name__)

CONSUMER_NAME = "notification-consumer"  # Set per consumer
MAX_RETRIES = 4
RETRY_DELAYS = [0, 1, 4, 16]  # seconds, exponential backoff


class EventHandler:
    """Base handler with idempotency and retry logic."""

    def __init__(self, consumer_name: str, session_factory):
        self.consumer_name = consumer_name
        self.session_factory = session_factory

    def handle(self, event: dict, topic: str, partition: int, offset: int):
        """Entry point — dedup check, process, record."""
        idempotency_key = event["data"].get("idempotency_key") or self._derive_key(event)

        with self.session_factory() as session:
            # Step 1: Check deduplication
            if is_already_processed(session, idempotency_key, self.consumer_name):
                logger.info(
                    "Skipping duplicate event",
                    extra={"idempotency_key": idempotency_key, "consumer": self.consumer_name},
                )
                return

            try:
                # Step 2: Process within transaction
                self._process(session, event)

                # Step 3: Record success (same transaction)
                mark_as_processed(
                    session=session,
                    idempotency_key=idempotency_key,
                    consumer_name=self.consumer_name,
                    event_type=event["type"],
                    event_id=event["id"],
                    topic=topic,
                    partition=partition,
                    offset=offset,
                )

                # Step 4: Commit atomically
                session.commit()

            except Exception as e:
                session.rollback()
                logger.error(
                    "Event processing failed",
                    extra={
                        "idempotency_key": idempotency_key,
                        "consumer": self.consumer_name,
                        "error": str(e),
                    },
                )
                raise  # Let retry mechanism handle it

    def _process(self, session: Session, event: dict):
        """Override in subclass with actual business logic."""
        raise NotImplementedError

    def _derive_key(self, event: dict) -> str:
        """Derive idempotency key from event if not embedded."""
        event_type = event["type"].replace("com.todo.", "")
        subject = event.get("subject", event["id"])
        return f"{event_type}:{subject}"
```

## Exactly-Once Simulation: Outbox + Dedup

The system achieves exactly-once semantics through two complementary patterns:

```
Producer side (Outbox):
┌─────────────────────────────────┐
│  BEGIN TRANSACTION              │
│    1. Write business data       │
│    2. Write OutboxEntry         │
│  COMMIT                         │
│                                 │
│  Outbox relay publishes to      │
│  Kafka (at-least-once)          │
└─────────────────────────────────┘
         │
         ▼  (may deliver duplicates)
Consumer side (Dedup):
┌─────────────────────────────────┐
│  BEGIN TRANSACTION              │
│    1. Check ProcessedEvent      │
│       → If exists: skip (ack)   │
│    2. Process business logic    │
│    3. Insert ProcessedEvent     │
│  COMMIT                         │
│                                 │
│  Manual offset commit (ack)     │
└─────────────────────────────────┘
```

**Guarantee**: Even if Kafka delivers the same event multiple times (due to producer retries, consumer rebalances, or broker failover), the consumer processes it exactly once because the `ProcessedEvent` insert and business logic are in the same database transaction.

## DLQ Routing for Permanent Failures

### When to Route to DLQ

| Failure Type              | Retryable? | Action                        |
|---------------------------|------------|-------------------------------|
| DB connection timeout     | Yes        | Retry with backoff            |
| Deserialization error     | No         | Route to DLQ immediately      |
| Unknown event type        | No         | Route to DLQ immediately      |
| Business rule violation   | No         | Route to DLQ immediately      |
| External API timeout      | Yes        | Retry with backoff            |
| Max retries exhausted     | —          | Route to DLQ                  |

### DLQ Message Envelope

```json
{
  "original_event": { "...full CloudEvent..." },
  "dlq_metadata": {
    "consumer_name": "notification-consumer",
    "consumer_group": "cg-notification-consumer",
    "original_topic": "todo.task.lifecycle",
    "original_partition": 2,
    "original_offset": 15432,
    "failure_reason": "Max retries exhausted",
    "error_message": "ConnectionError: Neon PostgreSQL unreachable",
    "retry_count": 4,
    "first_failure_at": "2026-01-15T10:30:00.000Z",
    "routed_to_dlq_at": "2026-01-15T10:31:05.000Z"
  }
}
```

### DLQ Router Implementation

```python
import json
import logging
from kafka import KafkaProducer

logger = logging.getLogger(__name__)

DLQ_TOPIC = "todo.dlq"


def route_to_dlq(
    producer: KafkaProducer,
    event: dict,
    consumer_name: str,
    consumer_group: str,
    original_topic: str,
    original_partition: int,
    original_offset: int,
    error: Exception,
    retry_count: int,
):
    """Route a permanently failed event to the DLQ."""
    dlq_message = {
        "original_event": event,
        "dlq_metadata": {
            "consumer_name": consumer_name,
            "consumer_group": consumer_group,
            "original_topic": original_topic,
            "original_partition": original_partition,
            "original_offset": original_offset,
            "failure_reason": "Max retries exhausted" if retry_count >= MAX_RETRIES else type(error).__name__,
            "error_message": str(error),
            "retry_count": retry_count,
            "routed_to_dlq_at": datetime.now(timezone.utc).isoformat(),
        },
    }

    producer.send(
        DLQ_TOPIC,
        key=original_topic.encode("utf-8"),
        value=json.dumps(dlq_message).encode("utf-8"),
    )
    producer.flush()

    logger.warning(
        "Event routed to DLQ",
        extra={
            "event_id": event.get("id"),
            "consumer": consumer_name,
            "original_topic": original_topic,
            "error": str(error),
        },
    )
```

## ProcessedEvent Cleanup

Old deduplication records should be purged periodically to prevent unbounded table growth:

```sql
-- Delete records older than 14 days (2x longest topic retention)
DELETE FROM processed_event
WHERE processed_at < NOW() - INTERVAL '14 days';
```

**Schedule**: Run daily via pg_cron or Kubernetes CronJob.

**Retention rule**: Keep records for at least 2x the longest source topic retention (max topic retention is 7 days for task.lifecycle → keep dedup records 14 days).

## Per-Consumer Configuration

| Consumer                 | Idempotency scope | Side effects                | Failure mode          |
|--------------------------|-------------------|-----------------------------|------------------------|
| `notification-consumer`  | Per user + event  | Send push/email             | DLQ (non-retryable)   |
| `audit-consumer`         | Per event         | Append audit row            | Retry indefinitely    |
| `analytics-consumer`     | Per event         | Increment counters          | DLQ (stale data OK)   |
| `recurrence-consumer`    | Per task.completed| Create next task occurrence  | DLQ (manual review)   |

**Notes**:
- `audit-consumer` retries indefinitely because audit completeness is critical
- `analytics-consumer` tolerates eventual consistency; DLQ events are not replayed (metrics self-correct)
- `recurrence-consumer` DLQ messages require manual review to avoid duplicate task creation

## Constraints Checklist

- [ ] `ProcessedEvent` table has unique constraint on `(idempotency_key, consumer_name)`
- [ ] Dedup check and business logic execute in the same database transaction
- [ ] Kafka offset commit happens only after successful transaction commit
- [ ] Idempotency keys are deterministic and ≤ 255 characters
- [ ] DLQ envelope preserves full original event and failure metadata
- [ ] Non-retryable errors route to DLQ immediately (no retry)
- [ ] Retryable errors use exponential backoff: 0s, 1s, 4s, 16s (cap 60s)
- [ ] ProcessedEvent records are cleaned up after 14 days
- [ ] Every consumer has a named consumer group with `cg-` prefix
- [ ] No consumer silently drops events — every event is processed or DLQ'd
