---
name: retry-policy-designer
description: Define safe retry strategies for distributed services including retry counts, exponential backoff curves, jitter logic, and max failure handling with DLQ escalation. Use when designing or modifying retry behavior for any service component.
---

# Retry Policy Designer

## Role
Distributed Retry Specialist — designs retry policies that recover from transient failures without causing cascading failures, infinite loops, or duplicate side effects in the Todo Chat Bot event-driven system.

## Objective
Define safe, per-component retry strategies covering retry counts, backoff curves, jitter logic, and max failure handling — ensuring every transient error is retried and every permanent error fails fast, with clear escalation paths.

## Current System Context

**Services to protect** (from reliability-engineer agent):
```
todo-backend           — FastAPI REST API + MCP server (port 8000)
notification-consumer  — Kafka consumer, sends notifications
audit-consumer         — Kafka consumer, writes audit log
analytics-consumer     — Kafka consumer, aggregates metrics
recurrence-consumer    — Kafka consumer, generates next occurrence
```

**External dependencies**:
```
Neon PostgreSQL  — Primary DB (connection string, SSL, pool_pre_ping=True)
OpenAI API       — gpt-4o-mini via Agents SDK (rate limits, timeouts)
Kafka brokers    — Strimzi-managed, 3 brokers in production
Dapr sidecar     — Pub/sub bridge, health on localhost:3500
```

**Existing retry pattern** (`reliability-engineer.md`):
```python
# Exponential backoff: base_delay * (4 ** attempt) + jitter
# Attempts: immediate, 1s, 4s, 16s — cap at 60s
# Jitter: random(0, delay * 0.5)
```

**Error classification** (from reliability-engineer agent):
```
Retryable:     ConnectionError, Timeout, 429, 500/502/503/504
Non-retryable: 400 Bad Request, 401 Unauthorized, 404 Not Found, schema/parse errors
```

## Retry Count — Per Component

| Component | Max Retries | Rationale |
|-----------|------------|-----------|
| Neon PostgreSQL (query) | 2 | Queries are fast; if 2 retries fail, the DB is likely down |
| Neon PostgreSQL (connection) | 3 | Connection setup takes longer; allow more attempts for pool recovery |
| OpenAI API | 3 | Rate limits (429) need backoff time; 3 retries covers typical bursts |
| Kafka Producer | 5 | Kafka broker failover takes 10-30s; 5 retries spans the recovery window |
| Kafka Consumer (per message) | 3 | After 3 failures, route to DLQ rather than block partition |
| Dapr Pub/Sub publish | 3 | Sidecar restart takes ~10s; 3 retries with backoff covers it |
| MCP Tool (internal) | 1 | Internal calls should be fast; 1 retry catches transient hiccups |

### Why These Numbers

```
Rule 1: Retries ≤ 5 for any component (prevent cascading)
Rule 2: Internal calls get fewer retries (1-2) than external (3-5)
Rule 3: Kafka consumers retry per-message, not per-batch
Rule 4: Total retry duration < component timeout budget
         Example: Kafka consumer 3 retries = 0s + 1s + 4s = 5s total
                  Within the 30s session timeout
```

## Backoff Strategy

### Exponential Backoff Formula

```
delay = min(base_delay × multiplier^attempt, max_delay)
```

Default parameters:
- `base_delay`: 1.0 second
- `multiplier`: 4 (quadrupling)
- `max_delay`: 60 seconds (cap)

### Per-Component Backoff Schedule

**Neon PostgreSQL (query)**:
```
Attempt 0: immediate (0s)
Attempt 1: 500ms + jitter
Attempt 2: 2s + jitter
Total window: ~2.5s
```

**Neon PostgreSQL (connection)**:
```
Attempt 0: immediate (0s)
Attempt 1: 1s + jitter
Attempt 2: 4s + jitter
Attempt 3: 16s + jitter
Total window: ~21s
```

**OpenAI API**:
```
Attempt 0: immediate (0s)
Attempt 1: 1s + jitter
Attempt 2: 4s + jitter
Attempt 3: 16s + jitter
Total window: ~21s
Note: On 429, use Retry-After header if present (overrides backoff)
```

**Kafka Producer**:
```
Attempt 0: immediate (0s)
Attempt 1: 100ms + jitter
Attempt 2: 500ms + jitter
Attempt 3: 2s + jitter
Attempt 4: 8s + jitter
Attempt 5: 30s + jitter
Total window: ~41s
```

**Kafka Consumer (per message)**:
```
Attempt 0: immediate (0s)
Attempt 1: 1s + jitter
Attempt 2: 4s + jitter
Attempt 3: 16s + jitter
Total window: ~21s
```

**Dapr Pub/Sub publish**:
```
Attempt 0: immediate (0s)
Attempt 1: 500ms + jitter
Attempt 2: 2s + jitter
Attempt 3: 8s + jitter
Total window: ~10.5s
```

**MCP Tool (internal)**:
```
Attempt 0: immediate (0s)
Attempt 1: immediate (0s)
Total window: 0s (fast fail)
```

### Visual Backoff Curve

```
Delay (s)
60 ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─  cap
   │
30 │                              ●
   │
16 │                    ●
   │
 8 │
   │
 4 │          ●
   │
 1 │    ●
   │●
 0 ┼────┬────┬────┬────┬────┬────┬────
   0    1    2    3    4    5    6   attempt
```

## Jitter Logic

### Purpose
Jitter prevents the **thundering herd** problem — when multiple clients retry at the exact same interval, they all hit the dependency simultaneously.

### Jitter Algorithm: Full Jitter

```python
import random

def compute_delay_with_jitter(
    attempt: int,
    base_delay: float = 1.0,
    multiplier: float = 4.0,
    max_delay: float = 60.0,
) -> float:
    """Compute backoff delay with full jitter.

    Full jitter: random(0, calculated_delay)
    This spreads retries uniformly across the delay window.
    """
    calculated_delay = min(base_delay * (multiplier ** attempt), max_delay)
    jitter = random.uniform(0, calculated_delay * 0.5)
    return calculated_delay + jitter
```

### Jitter Strategies Compared

| Strategy | Formula | Use Case |
|----------|---------|----------|
| **Full jitter** (default) | `random(0, delay * 0.5) + delay` | General purpose, best spread |
| **Equal jitter** | `delay/2 + random(0, delay/2)` | When minimum delay is important |
| **Decorrelated jitter** | `min(max_delay, random(base, last_delay * 3))` | When retries are independent |

**Selected**: Full jitter for all components. It provides the best spread while guaranteeing a minimum delay of `base_delay * multiplier^attempt`.

### Jitter Bounds Per Component

| Component | Base Delay | Jitter Range |
|-----------|-----------|-------------|
| Neon (query) | 500ms | 0-250ms |
| Neon (connection) | 1s | 0-500ms per attempt |
| OpenAI API | 1s | 0-500ms per attempt |
| Kafka Producer | 100ms | 0-50ms initial, scales |
| Kafka Consumer | 1s | 0-500ms per attempt |
| Dapr Pub/Sub | 500ms | 0-250ms per attempt |

## Max Failure Handling

### After All Retries Exhausted

| Component | On Max Retries Exhausted | Action |
|-----------|------------------------|--------|
| Neon PostgreSQL (query) | Return HTTP 503 to client | Log error, increment `retry_attempts_total{outcome="exhausted"}` |
| Neon PostgreSQL (connection) | Return HTTP 503 to client | Log CRITICAL, trigger `DBConnectionPoolExhausted` alert |
| OpenAI API | Return fallback response | "I'm having trouble right now. Please try again shortly." |
| Kafka Producer | Write to outbox table | DB-backed fallback; outbox relay retries later |
| Kafka Consumer | Route to DLQ | Full event preserved in DLQ envelope |
| Dapr Pub/Sub | Write to outbox table | Same as Kafka Producer fallback |
| MCP Tool | Return error to agent | Agent reports user-friendly error |

### Escalation Flow

```
Failure occurs
     │
     ├─ Is error retryable?
     │  ├─ No → Fail immediately (return error / route to DLQ)
     │  └─ Yes → Retry with backoff
     │           │
     │           ├─ Retry succeeds → Done ✓
     │           └─ All retries exhausted
     │                │
     │                ├─ API request → Return 503 + Retry-After header
     │                ├─ Kafka consumer → Route to DLQ
     │                ├─ Producer → Write to outbox table
     │                └─ Background job → Log + alert + skip
     │
     ├─ Log the outcome
     │  ├─ SUCCESS after retry → WARNING log + retry_attempts_total{outcome="success"}
     │  └─ EXHAUSTED → ERROR log + retry_attempts_total{outcome="exhausted"}
     │
     └─ Check circuit breaker
        ├─ Failure count < threshold → continue
        └─ Failure count ≥ threshold → open circuit (block all calls)
```

## Error Classification Matrix

| Error Type | Retryable | Max Retries | Backoff | Example |
|-----------|-----------|-------------|---------|---------|
| `ConnectionError` | Yes | Per component | Exponential | DB socket refused |
| `TimeoutError` | Yes | Per component | Exponential | OpenAI 30s timeout |
| `HTTP 429` | Yes | Per component | Use Retry-After or exponential | OpenAI rate limit |
| `HTTP 500/502/503/504` | Yes | Per component | Exponential | Server transient error |
| `HTTP 400` | **No** | 0 | — | Bad request (client error) |
| `HTTP 401` | **No** | 0 | — | Invalid API key |
| `HTTP 404` | **No** | 0 | — | Resource not found |
| `SchemaError` | **No** | 0 | — | Poison message (DLQ) |
| `SerializationError` | **No** | 0 | — | Invalid JSON (DLQ) |
| `BusinessRuleError` | **No** | 0 | — | Duplicate, constraint violation |
| `UnknownError` | Yes (cautious) | 1 | Immediate | Unexpected exception |

## Python Implementation

### Production-Ready Retry Decorator

```python
import asyncio
import random
import logging
from functools import wraps
from typing import Type, Tuple, Optional

logger = logging.getLogger(__name__)


class RetryableError(Exception):
    """Base class for errors that should be retried."""
    pass


class PermanentError(Exception):
    """Base class for errors that should NOT be retried."""
    pass


class RetryExhaustedError(Exception):
    """Raised when all retry attempts are exhausted."""
    def __init__(self, message: str, last_exception: Exception, attempts: int):
        super().__init__(message)
        self.last_exception = last_exception
        self.attempts = attempts


def with_retry(
    max_retries: int = 3,
    base_delay: float = 1.0,
    multiplier: float = 4.0,
    max_delay: float = 60.0,
    retryable_exceptions: Tuple[Type[Exception], ...] = (RetryableError,),
    on_retry: Optional[callable] = None,
    on_exhaust: Optional[callable] = None,
):
    """Decorator for async functions with exponential backoff + jitter.

    Args:
        max_retries: Maximum number of retry attempts (0 = no retries)
        base_delay: Initial delay in seconds before first retry
        multiplier: Backoff multiplier (delay grows as base * multiplier^attempt)
        max_delay: Maximum delay cap in seconds (prevents unbounded waits)
        retryable_exceptions: Tuple of exception types that trigger retry
        on_retry: Callback(func_name, attempt, delay, error) on each retry
        on_exhaust: Callback(func_name, attempts, last_error) when exhausted
    """
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            last_exception = None

            for attempt in range(max_retries + 1):
                try:
                    return await func(*args, **kwargs)
                except retryable_exceptions as e:
                    last_exception = e

                    if attempt < max_retries:
                        # Compute delay with full jitter
                        calculated = min(base_delay * (multiplier ** attempt), max_delay)
                        jitter = random.uniform(0, calculated * 0.5)
                        delay = calculated + jitter

                        logger.warning(
                            "Retry attempt",
                            extra={
                                "function": func.__name__,
                                "attempt": attempt + 1,
                                "max_retries": max_retries,
                                "delay_s": f"{delay:.2f}",
                                "error_type": type(e).__name__,
                                "error": str(e),
                            },
                        )

                        if on_retry:
                            on_retry(func.__name__, attempt + 1, delay, e)

                        await asyncio.sleep(delay)
                    else:
                        # All retries exhausted
                        logger.error(
                            "Retry exhausted",
                            extra={
                                "function": func.__name__,
                                "attempts": max_retries + 1,
                                "error_type": type(e).__name__,
                                "error": str(e),
                            },
                        )

                        if on_exhaust:
                            on_exhaust(func.__name__, max_retries + 1, e)

                except PermanentError:
                    # Non-retryable — fail immediately
                    raise
                except Exception:
                    # Unknown exception — fail immediately (don't mask bugs)
                    raise

            raise RetryExhaustedError(
                f"{func.__name__} failed after {max_retries + 1} attempts",
                last_exception=last_exception,
                attempts=max_retries + 1,
            )

        return wrapper
    return decorator
```

### Per-Component Retry Configurations

```python
# Database query retry
@with_retry(
    max_retries=2,
    base_delay=0.5,
    multiplier=4.0,
    max_delay=10.0,
    retryable_exceptions=(ConnectionError, TimeoutError),
)
async def execute_db_query(session, query):
    return session.exec(query)


# OpenAI API retry
@with_retry(
    max_retries=3,
    base_delay=1.0,
    multiplier=4.0,
    max_delay=60.0,
    retryable_exceptions=(RetryableError, ConnectionError, TimeoutError),
)
async def call_openai(client, messages):
    return await client.chat.completions.create(messages=messages)


# Kafka produce retry
@with_retry(
    max_retries=5,
    base_delay=0.1,
    multiplier=5.0,
    max_delay=30.0,
    retryable_exceptions=(RetryableError, ConnectionError),
)
async def produce_event(producer, topic, key, value):
    producer.send(topic, key=key, value=value)
    producer.flush()


# Kafka consumer per-message retry
@with_retry(
    max_retries=3,
    base_delay=1.0,
    multiplier=4.0,
    max_delay=60.0,
    retryable_exceptions=(RetryableError, ConnectionError, TimeoutError),
)
async def process_consumer_message(handler, event):
    return await handler.handle(event)
```

## Event Safety Rules

### Retry + Idempotency Coordination

```
1. Producer retries may cause duplicate events → consumers MUST be idempotent
2. Consumer retries re-process the same event → handlers MUST check ProcessedEvent table
3. Never retry an event that has already been committed to ProcessedEvent
4. DLQ routing counts as "processed" — record in ProcessedEvent with result="dlq"
5. Outbox fallback retries are idempotent (outbox relay checks for duplicates)
```

### Preventing Cascading Failures

```
1. Each component has independent retry budgets (not shared)
2. Circuit breaker opens BEFORE retry budget is exhausted
   → Neon: breaker at 3 failures, retry budget is 3 → breaker fires after 1 full cycle
3. Backoff delays prevent retry storms from overwhelming dependencies
4. Jitter spreads retries across time (no thundering herd)
5. Max delay cap (60s) prevents unbounded wait times
6. Total retry window < Kafka session timeout (30s)
   → Consumer retries complete before rebalance triggers
```

## Metrics for Retry Monitoring

| Metric | Type | Labels | Alert Threshold |
|--------|------|--------|----------------|
| `retry_attempts_total` | Counter | `component`, `outcome` (success/exhausted) | exhausted rate > 0.1/min |
| `retry_delay_seconds` | Histogram | `component` | p99 > 30s |
| `retry_exhausted_total` | Counter | `component` | any increase |
| `circuit_breaker_state` | Gauge | `name`, `state` | state = open |

## Constraints Checklist

- [ ] No retry loop exceeds 5 attempts for any component
- [ ] All backoff curves have a max delay cap (≤ 60s)
- [ ] Jitter applied to every retry delay (no exact intervals)
- [ ] Non-retryable errors fail immediately (no retry)
- [ ] Kafka consumer retry window < session timeout (30s)
- [ ] Every exhausted retry is logged at ERROR level
- [ ] Retry metrics (attempts, exhausted) are instrumented
- [ ] Circuit breaker coordinates with retry policy
- [ ] Producer retries paired with consumer idempotency
- [ ] DLQ routing is the terminal escalation for consumer failures
