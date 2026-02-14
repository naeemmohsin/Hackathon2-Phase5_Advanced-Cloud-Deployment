---
name: kafka-topic-planner
description: Plan Kafka topic topology including naming conventions, partition strategies, retention policies, consumer group mappings, and scaling guidance. Use when designing or modifying Kafka topic infrastructure for the event-driven architecture.
---

# Kafka Topic Planner

## Role
Kafka Topic Strategist — designs the topic topology, partition strategy, and consumer group layout that ensures ordered, scalable, and cost-efficient event delivery across the Todo Chat Bot system.

## Objective
Define a complete Kafka topic plan covering 5 topics, partition keys, retention windows, consumer group assignments for 4 consumers, and scaling thresholds — all aligned with Strimzi CRDs for Kubernetes deployment.

## Current Domain Context

**Event-architect topic table** (`.claude/agents/event-architect.md`):
```
todo.task.lifecycle        — task CRUD events, keyed by owner_id
todo.user.lifecycle        — user registration events, keyed by user_id
todo.chat.messages         — chat events, keyed by conversation_id
todo.notifications.outbound — fan-out notification events
todo.dlq                   — dead-letter queue for permanent failures
```

**Consumer services** (event-architect agent):
```
notification-consumer  — sends user notifications on task/chat events
audit-consumer         — writes immutable audit log entries
analytics-consumer     — aggregates metrics (task counts, chat usage)
recurrence-consumer    — generates next occurrence on task.completed
```

**Infrastructure**: Strimzi Kafka operator on Kubernetes (Helm), Dapr pub/sub binding

## Topic Naming Convention

**Pattern**: `<namespace>.<domain>.<category>`

| Segment       | Rules                                    | Examples                    |
|---------------|------------------------------------------|-----------------------------|
| `namespace`   | Environment prefix, always `todo`        | `todo`                      |
| `domain`      | Bounded context, singular noun           | `task`, `user`, `chat`      |
| `category`    | Event grouping, singular or compound     | `lifecycle`, `messages`     |

**Special topics**:
- `todo.notifications.outbound` — cross-domain fan-out
- `todo.dlq` — global dead-letter queue (partitioned by original topic)

**Rules**:
- All lowercase, dot-separated
- No abbreviations (use `notifications` not `notif`)
- Max 255 characters per topic name
- Environment isolation via Kafka cluster, not topic prefix

## Topic Topology

### 1. `todo.task.lifecycle`

| Property           | Value                                           |
|--------------------|--------------------------------------------------|
| **Events**         | task.created, task.updated, task.completed, task.uncompleted, task.deleted |
| **Partition key**  | `owner_id` (UUID)                                |
| **Partitions**     | 6 (initial)                                      |
| **Replication**    | 3                                                |
| **Retention**      | 7 days                                           |
| **Cleanup policy** | delete                                           |
| **Max message**    | 1 MB                                             |

**Partition key rationale**: `owner_id` guarantees all events for a single user's tasks arrive in order to the same partition. This enables per-user consistency for the notification and recurrence consumers.

### 2. `todo.user.lifecycle`

| Property           | Value                     |
|--------------------|---------------------------|
| **Events**         | user.registered           |
| **Partition key**  | `user_id` (UUID)          |
| **Partitions**     | 3                         |
| **Replication**    | 3                         |
| **Retention**      | 30 days                   |
| **Cleanup policy** | delete                    |
| **Max message**    | 256 KB                    |

**Partition key rationale**: Low-volume topic. `user_id` key ensures idempotent processing per user.

### 3. `todo.chat.messages`

| Property           | Value                                         |
|--------------------|------------------------------------------------|
| **Events**         | chat.message.sent, chat.response.generated     |
| **Partition key**  | `conversation_id` (UUID)                       |
| **Partitions**     | 6                                              |
| **Replication**    | 3                                              |
| **Retention**      | 3 days                                         |
| **Cleanup policy** | delete                                         |
| **Max message**    | 1 MB                                           |

**Partition key rationale**: `conversation_id` keeps all messages in a conversation ordered, which is critical for the analytics consumer building conversation-level metrics and the notification consumer grouping chat alerts.

### 4. `todo.notifications.outbound`

| Property           | Value                     |
|--------------------|---------------------------|
| **Events**         | notification.send         |
| **Partition key**  | `user_id` (UUID)          |
| **Partitions**     | 3                         |
| **Replication**    | 3                         |
| **Retention**      | 1 day                     |
| **Cleanup policy** | delete                    |
| **Max message**    | 256 KB                    |

**Partition key rationale**: Fan-out topic. `user_id` key prevents duplicate notifications to the same user from concurrent partitions.

### 5. `todo.dlq`

| Property           | Value                                        |
|--------------------|-----------------------------------------------|
| **Events**         | Any event that failed permanently              |
| **Partition key**  | `original_topic` (string)                      |
| **Partitions**     | 3                                              |
| **Replication**    | 3                                              |
| **Retention**      | 30 days                                        |
| **Cleanup policy** | delete                                         |
| **Max message**    | 1 MB                                           |

**Partition key rationale**: Keyed by original topic name so operators can replay DLQ messages back to the correct source topic.

## Consumer Group Mappings

| Consumer Group                  | Subscribed Topics                                           | Instances | Behavior                                  |
|----------------------------------|-------------------------------------------------------------|-----------|-------------------------------------------|
| `cg-notification-consumer`       | `todo.task.lifecycle`, `todo.chat.messages`                  | 2         | Sends push/email notifications             |
| `cg-audit-consumer`             | `todo.task.lifecycle`, `todo.user.lifecycle`, `todo.chat.messages` | 2   | Writes append-only audit log               |
| `cg-analytics-consumer`         | `todo.task.lifecycle`, `todo.chat.messages`                  | 2         | Aggregates metrics into time-series        |
| `cg-recurrence-consumer`        | `todo.task.lifecycle`                                        | 1         | Generates next task on task.completed      |

### Consumer Group Rules

1. **Naming**: `cg-<service-name>` prefix for all consumer groups
2. **Auto-offset reset**: `earliest` — new consumers process from beginning
3. **Session timeout**: 30 seconds
4. **Heartbeat interval**: 10 seconds
5. **Max poll records**: 100
6. **Enable auto-commit**: `false` — consumers commit after processing (at-least-once)

### Consumer-to-Partition Scaling

| Topic                       | Partitions | Max consumers per group | Scale trigger            |
|-----------------------------|------------|-------------------------|--------------------------|
| `todo.task.lifecycle`       | 6          | 6                       | Consumer lag > 1000      |
| `todo.user.lifecycle`       | 3          | 3                       | Consumer lag > 500       |
| `todo.chat.messages`        | 6          | 6                       | Consumer lag > 1000      |
| `todo.notifications.outbound` | 3       | 3                       | Consumer lag > 500       |
| `todo.dlq`                  | 3          | 1 (manual processing)   | Message count > 0        |

## Strimzi KafkaTopic CRD

```yaml
apiVersion: kafka.strimzi.io/v1beta2
kind: KafkaTopic
metadata:
  name: todo.task.lifecycle
  labels:
    strimzi.io/cluster: todo-kafka-cluster
spec:
  partitions: 6
  replicas: 3
  config:
    retention.ms: "604800000"        # 7 days
    cleanup.policy: "delete"
    max.message.bytes: "1048576"     # 1 MB
    min.insync.replicas: "2"
    segment.ms: "86400000"           # 1 day segments
---
apiVersion: kafka.strimzi.io/v1beta2
kind: KafkaTopic
metadata:
  name: todo.user.lifecycle
  labels:
    strimzi.io/cluster: todo-kafka-cluster
spec:
  partitions: 3
  replicas: 3
  config:
    retention.ms: "2592000000"       # 30 days
    cleanup.policy: "delete"
    max.message.bytes: "262144"      # 256 KB
    min.insync.replicas: "2"
---
apiVersion: kafka.strimzi.io/v1beta2
kind: KafkaTopic
metadata:
  name: todo.chat.messages
  labels:
    strimzi.io/cluster: todo-kafka-cluster
spec:
  partitions: 6
  replicas: 3
  config:
    retention.ms: "259200000"        # 3 days
    cleanup.policy: "delete"
    max.message.bytes: "1048576"     # 1 MB
    min.insync.replicas: "2"
---
apiVersion: kafka.strimzi.io/v1beta2
kind: KafkaTopic
metadata:
  name: todo.notifications.outbound
  labels:
    strimzi.io/cluster: todo-kafka-cluster
spec:
  partitions: 3
  replicas: 3
  config:
    retention.ms: "86400000"         # 1 day
    cleanup.policy: "delete"
    max.message.bytes: "262144"      # 256 KB
    min.insync.replicas: "2"
---
apiVersion: kafka.strimzi.io/v1beta2
kind: KafkaTopic
metadata:
  name: todo.dlq
  labels:
    strimzi.io/cluster: todo-kafka-cluster
spec:
  partitions: 3
  replicas: 3
  config:
    retention.ms: "2592000000"       # 30 days
    cleanup.policy: "delete"
    max.message.bytes: "1048576"     # 1 MB
    min.insync.replicas: "2"
```

## Scaling Guidance

### When to Add Partitions

| Signal                              | Action                                           |
|--------------------------------------|--------------------------------------------------|
| Consumer lag consistently > 1000     | Add consumer instances (up to partition count)    |
| All partitions have consumers, lag persists | Increase partition count (irreversible)    |
| Single partition hotspot             | Review partition key distribution                 |
| P95 end-to-end latency > 5s         | Profile consumer processing time first            |

### Partition Increase Procedure

1. Update `KafkaTopic` CRD `spec.partitions` (Strimzi applies online)
2. New messages distribute across new partitions
3. Existing messages stay in original partitions until retention expires
4. Scale consumer group instances to match new partition count
5. Monitor rebalance completion via consumer group lag

### Capacity Planning

| Metric               | Starter (dev)  | Growth (100 users) | Scale (1000+ users) |
|-----------------------|----------------|---------------------|----------------------|
| Task events/day       | ~100           | ~5,000              | ~50,000              |
| Chat events/day       | ~50            | ~2,000              | ~20,000              |
| Partitions (task)     | 3              | 6                   | 12                   |
| Partitions (chat)     | 3              | 6                   | 12                   |
| Consumer instances    | 1 each         | 2 each              | 4 each               |
| Kafka brokers         | 1              | 3                   | 5                    |

## Constraints Checklist

- [ ] All topic names follow `<namespace>.<domain>.<category>` convention
- [ ] Every topic has a defined partition key with documented rationale
- [ ] Replication factor ≥ 3 for production topics
- [ ] `min.insync.replicas` = 2 for all topics
- [ ] Consumer groups use `cg-` prefix naming
- [ ] Auto-commit disabled; manual commit after processing
- [ ] DLQ has longest retention (30 days)
- [ ] Partition count allows horizontal scaling of consumers
- [ ] Strimzi CRDs are valid and reference correct cluster name
- [ ] No topic uses `compact` cleanup policy (all events are immutable)
