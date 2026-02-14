---
name: observability-structure-designer
description: Design logging, metrics, and tracing layouts including structured JSON log formats, Prometheus metric definitions, health endpoint structures, and alert thresholds for production monitoring. Use when implementing or reviewing observability infrastructure.
---

# Observability Structure Designer

## Role
Observability Architect — designs the three pillars of observability (logs, metrics, traces) for the Todo Chat Bot system, ensuring every request is traceable via correlation ID, every metric is production-monitoring ready, and every log is structured JSON.

## Objective
Design a complete observability layout covering structured JSON logging, Prometheus metric definitions, health endpoint structure, and alerting thresholds — enabling the operations team to detect, diagnose, and resolve issues in production within minutes.

## Current System Context

**Services to instrument** (from reliability-engineer agent):
```
todo-backend           — FastAPI (port 8000), /health endpoint exists
notification-consumer  — Kafka consumer service
audit-consumer         — Kafka consumer service
analytics-consumer     — Kafka consumer service
recurrence-consumer    — Kafka consumer service
```

**Existing observability** (from reliability-engineer agent):
```
Logging:     structlog configured (JSON renderer, contextvars for correlation_id)
Metrics:     14 Prometheus metrics defined (http, db, openai, kafka, dlq, circuit, mcp)
Alerting:    11 AlertManager rules (error rate, latency, consumer lag, DLQ, circuit breaker)
Health:      /health/live, /health/ready, /health/startup endpoints designed
Dashboards:  5 Grafana dashboards planned (overview, API, Kafka, consumers, circuits)
```

**Monitoring stack**:
```
Prometheus   — scrape interval 15s, retention 15d
Grafana      — dashboards + alerting
Loki         — log aggregation (via Promtail agents)
AlertManager — routing: critical → PagerDuty/Slack, warning → Slack, info → log
```

**Key constraint**: Correlation ID propagated through API → Service → MCP Tool → Event → Consumer

## Structured Log Format

### JSON Log Schema

Every log line MUST be a single JSON object with these fields:

```json
{
  "timestamp": "2026-02-14T10:30:00.123Z",
  "level": "INFO",
  "service": "todo-backend",
  "component": "task_service",
  "event": "task_created",
  "correlation_id": "req-abc123-def456",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "duration_ms": 45,
  "metadata": {}
}
```

### Field Definitions

| Field | Type | Required | Source | Description |
|-------|------|----------|--------|-------------|
| `timestamp` | ISO 8601 | Yes | structlog `TimeStamper` | UTC timestamp with milliseconds |
| `level` | enum | Yes | structlog `add_log_level` | DEBUG, INFO, WARNING, ERROR, CRITICAL |
| `service` | string | Yes | Config / env var | Service name (e.g., `todo-backend`) |
| `component` | string | Yes | Logger name | Module/class producing the log |
| `event` | string | Yes | Developer | Descriptive event name (snake_case) |
| `correlation_id` | string | Yes | Request header / generated | Ties logs across the entire request chain |
| `trace_id` | string | Conditional | OpenTelemetry | W3C trace ID (when tracing enabled) |
| `span_id` | string | Conditional | OpenTelemetry | W3C span ID (when tracing enabled) |
| `user_id` | UUID | When available | Auth context | Authenticated user (never in public logs) |
| `duration_ms` | int | When applicable | Measured | Operation duration in milliseconds |
| `error_type` | string | On errors | Exception class | Python exception class name |
| `error_message` | string | On errors | Exception message | Error description (first 500 chars) |
| `retry_attempt` | int | On retries | Retry decorator | Current retry attempt number |
| `metadata` | object | Optional | Developer | Additional context (task_id, topic, etc.) |

### Log Level Rules

| Level | When to Use | Examples |
|-------|------------|---------|
| **DEBUG** | Detailed diagnostic info (dev/staging only) | Tool call inputs/outputs, SQL queries, full request bodies |
| **INFO** | Normal operations worth recording | Request received, task created, event published, consumer started |
| **WARNING** | Something unexpected but recovered | Retry attempt, circuit half-open, slow query (>1s), stale cache |
| **ERROR** | Operation failed, needs attention | Failed after retries, circuit opened, DLQ routed, auth failure |
| **CRITICAL** | System-level failure, immediate action needed | All Kafka brokers down, DB unreachable, secret missing, OOM |

### Never Log (Security Rules)

```
NEVER include in ANY log level:
- Passwords or password hashes
- API keys (OPENAI_API_KEY, JWT_SECRET, BETTER_AUTH_SECRET)
- Database connection strings (contain credentials)
- Full SQL queries with parameter values
- User email addresses (PII) — use user_id instead
- Request/response bodies containing auth tokens
- Credit card numbers or SSNs
```

### structlog Configuration

```python
import logging
import structlog
import uuid
from starlette.requests import Request


def configure_logging(service_name: str, log_level: str = "INFO"):
    """Configure structured JSON logging with structlog."""

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.filter_by_level,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(
            getattr(logging, log_level.upper())
        ),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )

    # Bind service name globally
    structlog.contextvars.bind_contextvars(service=service_name)
```

### Correlation ID Middleware

```python
@app.middleware("http")
async def correlation_id_middleware(request: Request, call_next):
    """Inject correlation ID into every request context."""
    # Use incoming header or generate new
    correlation_id = request.headers.get(
        "X-Request-ID",
        request.headers.get("X-Correlation-ID", str(uuid.uuid4()))
    )

    # Bind to structlog context (available in all downstream logs)
    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(
        correlation_id=correlation_id,
        service="todo-backend",
    )

    # Process request
    logger = structlog.get_logger()
    logger.info(
        "request_started",
        method=request.method,
        path=request.url.path,
        client_ip=request.client.host,
    )

    response = await call_next(request)

    # Propagate correlation ID in response
    response.headers["X-Request-ID"] = correlation_id
    response.headers["X-Correlation-ID"] = correlation_id

    logger.info(
        "request_completed",
        method=request.method,
        path=request.url.path,
        status_code=response.status_code,
    )

    return response
```

### Correlation ID Propagation Chain

```
Browser → Frontend → Backend API → Service Layer → MCP Tool → Kafka Event → Consumer
                        │                              │             │           │
                   X-Request-ID                   log context   correlationid   log context
                   (HTTP header)                  (structlog)   (CloudEvent)    (structlog)

All log entries across the chain share the same correlation_id,
enabling end-to-end request tracing in Loki/Grafana.
```

## Required Metrics List

### Prometheus Metrics — Full Inventory

#### HTTP / API Metrics

| Metric | Type | Labels | Purpose |
|--------|------|--------|---------|
| `http_requests_total` | Counter | `method`, `endpoint`, `status_code` | Request rate, error rate |
| `http_request_duration_seconds` | Histogram | `method`, `endpoint` | Latency distribution (p50/p95/p99) |
| `http_request_size_bytes` | Histogram | `method`, `endpoint` | Request payload sizes |
| `http_response_size_bytes` | Histogram | `method`, `endpoint` | Response payload sizes |
| `http_active_requests` | Gauge | `method` | Concurrent in-flight requests |

#### Database Metrics

| Metric | Type | Labels | Purpose |
|--------|------|--------|---------|
| `db_query_duration_seconds` | Histogram | `operation`, `table` | Query performance |
| `db_connections_active` | Gauge | `pool` | Pool utilization |
| `db_connections_max` | Gauge | `pool` | Pool capacity (for ratio alerts) |
| `db_errors_total` | Counter | `operation`, `error_type` | DB failure tracking |

#### OpenAI API Metrics

| Metric | Type | Labels | Purpose |
|--------|------|--------|---------|
| `openai_requests_total` | Counter | `model`, `status` | API call volume and success rate |
| `openai_request_duration_seconds` | Histogram | `model` | LLM response latency |
| `openai_tokens_total` | Counter | `model`, `type` (prompt/completion) | Token usage tracking |

#### Kafka / Event Metrics

| Metric | Type | Labels | Purpose |
|--------|------|--------|---------|
| `kafka_events_published_total` | Counter | `topic`, `status` | Producer health |
| `kafka_events_consumed_total` | Counter | `topic`, `consumer`, `status` | Consumer throughput |
| `kafka_consumer_lag` | Gauge | `topic`, `consumer_group`, `partition` | Consumer backlog |
| `kafka_event_processing_duration_seconds` | Histogram | `topic`, `consumer` | Event processing time |

#### Reliability Metrics

| Metric | Type | Labels | Purpose |
|--------|------|--------|---------|
| `retry_attempts_total` | Counter | `component`, `outcome` | Retry effectiveness |
| `circuit_breaker_state` | Gauge | `name`, `state` | Circuit breaker status (0=closed, 1=open, 2=half_open) |
| `dlq_messages_total` | Counter | `source_topic`, `consumer`, `failure_type` | DLQ volume |
| `dlq_pending_count` | Gauge | `consumer` | Unprocessed DLQ messages |

#### MCP Tool Metrics

| Metric | Type | Labels | Purpose |
|--------|------|--------|---------|
| `mcp_tool_calls_total` | Counter | `tool`, `status` | Tool usage patterns |
| `mcp_tool_duration_seconds` | Histogram | `tool` | Tool execution time |

### FastAPI Instrumentation

```python
from prometheus_client import Counter, Histogram, Gauge
from prometheus_fastapi_instrumentator import Instrumentator

# Auto-instrument HTTP metrics
Instrumentator().instrument(app).expose(app, endpoint="/metrics")

# Custom business metrics
TASK_CREATED = Counter(
    "tasks_created_total",
    "Total tasks created",
    ["user_tier"],
)

OPENAI_DURATION = Histogram(
    "openai_request_duration_seconds",
    "OpenAI API request duration",
    ["model"],
    buckets=[0.5, 1, 2, 5, 10, 15, 30, 60],
)

DB_QUERY_DURATION = Histogram(
    "db_query_duration_seconds",
    "Database query duration",
    ["operation", "table"],
    buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1, 2, 5],
)
```

## Health Endpoint Structure

### Three-Layer Health Model

| Endpoint | Purpose | K8s Probe | Fail Impact |
|----------|---------|-----------|-------------|
| `/health/live` | Is the process running? | `livenessProbe` | Pod killed and restarted |
| `/health/ready` | Can it serve traffic? | `readinessProbe` | Removed from Service endpoints |
| `/health/startup` | Has it finished initializing? | `startupProbe` | Blocks liveness/readiness until ready |

### Implementation

```python
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from sqlmodel import text, Session
import httpx

@app.get("/health/live")
def liveness():
    """Liveness: process is alive. No dependency checks."""
    return {"status": "alive", "service": "todo-backend"}


@app.get("/health/ready")
async def readiness():
    """Readiness: all dependencies reachable."""
    checks = {}

    # Database connectivity
    try:
        with Session(engine) as session:
            session.exec(text("SELECT 1"))
        checks["database"] = {"status": "ok", "latency_ms": 0}
    except Exception as e:
        checks["database"] = {"status": "fail", "error": str(e)[:100]}

    # Dapr sidecar health
    try:
        resp = httpx.get("http://localhost:3500/v1.0/healthz", timeout=2)
        checks["dapr"] = {
            "status": "ok" if resp.status_code == 200 else "fail"
        }
    except Exception:
        checks["dapr"] = {"status": "fail", "error": "sidecar unreachable"}

    all_ok = all(c["status"] == "ok" for c in checks.values())
    return JSONResponse(
        content={
            "status": "ready" if all_ok else "degraded",
            "checks": checks,
        },
        status_code=200 if all_ok else 503,
    )


@app.get("/health/startup")
def startup():
    """Startup: initialization complete."""
    return {
        "status": "started",
        "service": "todo-backend",
        "version": settings.app_version,
    }
```

### K8s Probe Configuration

```yaml
livenessProbe:
  httpGet:
    path: /health/live
    port: 8000
  initialDelaySeconds: 10
  periodSeconds: 10
  timeoutSeconds: 3
  failureThreshold: 3
  successThreshold: 1

readinessProbe:
  httpGet:
    path: /health/ready
    port: 8000
  initialDelaySeconds: 15
  periodSeconds: 5
  timeoutSeconds: 5
  failureThreshold: 2
  successThreshold: 1

startupProbe:
  httpGet:
    path: /health/startup
    port: 8000
  initialDelaySeconds: 5
  periodSeconds: 3
  timeoutSeconds: 3
  failureThreshold: 10
  successThreshold: 1
```

### Consumer Health Endpoints

Each Kafka consumer service also exposes health endpoints:

```python
# Consumer health (simpler — no HTTP server, uses a health file or lightweight HTTP)
@consumer_app.get("/health/live")
def consumer_liveness():
    return {"status": "alive", "consumer": CONSUMER_NAME}

@consumer_app.get("/health/ready")
def consumer_readiness():
    checks = {}

    # Kafka connectivity
    try:
        kafka_consumer.poll(timeout_ms=100)
        checks["kafka"] = {"status": "ok"}
    except Exception:
        checks["kafka"] = {"status": "fail"}

    # Database (for ProcessedEvent table)
    try:
        with Session(engine) as session:
            session.exec(text("SELECT 1"))
        checks["database"] = {"status": "ok"}
    except Exception:
        checks["database"] = {"status": "fail"}

    all_ok = all(c["status"] == "ok" for c in checks.values())
    return JSONResponse(
        content={"status": "ready" if all_ok else "degraded", "checks": checks},
        status_code=200 if all_ok else 503,
    )
```

## Alert Thresholds

### Availability Alerts

| Alert | PromQL Expression | Duration | Severity | Threshold Rationale |
|-------|------------------|----------|----------|-------------------|
| **HighErrorRate** | `sum(rate(http_requests_total{status=~"5.."}[5m])) / sum(rate(http_requests_total[5m])) > 0.05` | 2 min | critical | >5% errors sustained = systemic issue |
| **BackendDown** | `up{job="todo-backend"} == 0` | 1 min | critical | Service completely unreachable |
| **ConsumerDown** | `up{job=~".*-consumer"} == 0` | 2 min | critical | Consumer pod not responding |

### Latency Alerts

| Alert | PromQL Expression | Duration | Severity | Threshold Rationale |
|-------|------------------|----------|----------|-------------------|
| **HighP95Latency** | `histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m])) > 2` | 5 min | warning | p95 > 2s = degraded user experience |
| **HighP99Latency** | `histogram_quantile(0.99, rate(http_request_duration_seconds_bucket[5m])) > 5` | 3 min | critical | p99 > 5s = severe performance issue |
| **OpenAILatencySpike** | `histogram_quantile(0.95, rate(openai_request_duration_seconds_bucket[5m])) > 15` | 3 min | warning | OpenAI p95 > 15s = upstream degradation |
| **SlowDBQueries** | `histogram_quantile(0.95, rate(db_query_duration_seconds_bucket[5m])) > 1` | 5 min | warning | DB p95 > 1s = missing index or heavy query |

### Kafka / Event Alerts

| Alert | PromQL Expression | Duration | Severity | Threshold Rationale |
|-------|------------------|----------|----------|-------------------|
| **ConsumerLagHigh** | `kafka_consumer_lag > 1000` | 5 min | warning | >1000 messages behind = processing bottleneck |
| **ConsumerLagCritical** | `kafka_consumer_lag > 10000` | 2 min | critical | >10K behind = consumer likely stuck |
| **KafkaProducerFailures** | `rate(kafka_events_published_total{status="error"}[5m]) > 0.1` | 2 min | critical | Producer errors = events being lost |
| **DLQMessagesPresent** | `increase(dlq_messages_total[5m]) > 0` | 0 min | warning | Any DLQ message needs investigation |
| **DLQHighVolume** | `increase(dlq_messages_total[15m]) > 10` | 0 min | critical | DLQ spike = systemic consumer failure |

### Resource Alerts

| Alert | PromQL Expression | Duration | Severity | Threshold Rationale |
|-------|------------------|----------|----------|-------------------|
| **HighMemoryUsage** | `container_memory_working_set_bytes / container_spec_memory_limit_bytes > 0.85` | 5 min | warning | >85% memory = OOMKill risk |
| **HighCPUUsage** | `rate(container_cpu_usage_seconds_total[5m]) / container_spec_cpu_quota * 100 > 80` | 5 min | warning | >80% CPU = throttling risk |
| **DBConnectionPoolExhausted** | `db_connections_active / db_connections_max > 0.9` | 2 min | critical | >90% pool = new requests will block |
| **PodRestartLoop** | `increase(kube_pod_container_status_restarts_total[15m]) > 3` | 0 min | critical | >3 restarts in 15m = CrashLoopBackOff |

### Circuit Breaker Alerts

| Alert | PromQL Expression | Duration | Severity | Threshold Rationale |
|-------|------------------|----------|----------|-------------------|
| **CircuitBreakerOpen** | `circuit_breaker_state{state="open"} == 1` | 0 min | critical | Dependency is down, requests failing fast |
| **CircuitBreakerFlapping** | `changes(circuit_breaker_state[15m]) > 4` | 0 min | warning | Unstable dependency, intermittent failures |

### Alert Routing

```yaml
# AlertManager route configuration
route:
  receiver: default
  group_by: [alertname, service]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - match:
        severity: critical
      receiver: pagerduty-critical
      repeat_interval: 30m
    - match:
        severity: warning
      receiver: slack-monitoring
      repeat_interval: 4h

receivers:
  - name: default
    # Log only
  - name: pagerduty-critical
    pagerduty_configs:
      - service_key: "<pagerduty-integration-key>"
  - name: slack-monitoring
    slack_configs:
      - channel: "#monitoring"
        send_resolved: true
```

## Grafana Dashboard Specifications

| Dashboard | Key Panels | Refresh |
|-----------|-----------|---------|
| **System Overview** | Request rate, error rate (%), p95 latency, active pods, uptime percentage | 30s |
| **API Performance** | Per-endpoint latency heatmap, throughput by endpoint, slow queries, MCP tool call distribution | 30s |
| **Kafka & Events** | Producer rate, consumer lag per partition, DLQ count, event processing latency | 15s |
| **Consumer Health** | Per-consumer throughput, error rate, retry count, DLQ routing rate, processing duration | 15s |
| **Dependencies & Circuits** | Circuit state timeline, OpenAI latency, DB connection pool, failure/recovery timeline | 30s |

## Constraints Checklist

- [ ] All logs are JSON format (no plaintext, no multi-line stack traces)
- [ ] Every log entry includes `correlation_id` field
- [ ] Correlation ID propagated across HTTP headers, structlog context, and CloudEvents
- [ ] No sensitive data in logs (passwords, API keys, tokens, PII)
- [ ] All 26 Prometheus metrics defined with correct types and labels
- [ ] Health endpoints: `/health/live` (liveness), `/health/ready` (readiness), `/health/startup` (startup)
- [ ] Readiness probe checks database + Dapr connectivity
- [ ] All alert thresholds documented with rationale
- [ ] Critical alerts route to PagerDuty, warnings to Slack
- [ ] Alert expressions use rate() over 5-minute windows (smooth out spikes)
- [ ] Consumer services expose health endpoints for K8s probes
- [ ] Log levels follow documented rules (DEBUG/INFO/WARNING/ERROR/CRITICAL)
