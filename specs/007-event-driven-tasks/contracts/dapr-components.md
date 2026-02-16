# Contract: Dapr Component Configuration

**Feature**: 007-event-driven-tasks
**Date**: 2026-02-14
**Type**: Dapr component YAML definitions for Pub/Sub and infrastructure

## Pub/Sub Component (Kafka)

### Minikube Configuration

```yaml
apiVersion: dapr.io/v1alpha1
kind: Component
metadata:
  name: todo-pubsub
  namespace: default
spec:
  type: pubsub.kafka
  version: v1
  metadata:
    - name: brokers
      value: "kafka-cluster-kafka-bootstrap.kafka.svc.cluster.local:9092"
    - name: consumerGroup
      value: "cg-default"
    - name: authType
      value: "none"
    - name: disableTls
      value: "true"
    - name: maxMessageBytes
      value: "1048576"
```

### Production Configuration (template)

```yaml
apiVersion: dapr.io/v1alpha1
kind: Component
metadata:
  name: todo-pubsub
  namespace: production
spec:
  type: pubsub.kafka
  version: v1
  metadata:
    - name: brokers
      value: "{{ .Values.kafka.brokers }}"
    - name: consumerGroup
      value: "{{ .Values.kafka.consumerGroup }}"
    - name: authType
      value: "password"
    - name: saslUsername
      secretKeyRef:
        name: kafka-credentials
        key: username
    - name: saslPassword
      secretKeyRef:
        name: kafka-credentials
        key: password
    - name: disableTls
      value: "false"
```

## Kafka Topic (Strimzi CRD)

```yaml
apiVersion: kafka.strimzi.io/v1beta2
kind: KafkaTopic
metadata:
  name: task-events
  namespace: kafka
  labels:
    strimzi.io/cluster: kafka-cluster
spec:
  partitions: 3
  replicas: 1
  config:
    retention.ms: "604800000"
    cleanup.policy: "delete"
    max.message.bytes: "1048576"
```

- **Partitions**: 3 (allows up to 3 parallel consumers per group)
- **Replicas**: 1 (Minikube single-node; increase for production)
- **Retention**: 7 days (604800000ms)

## Strimzi Kafka Cluster (Minikube)

```yaml
apiVersion: kafka.strimzi.io/v1beta2
kind: Kafka
metadata:
  name: kafka-cluster
  namespace: kafka
spec:
  kafka:
    version: 3.7.0
    replicas: 1
    listeners:
      - name: plain
        port: 9092
        type: internal
        tls: false
    config:
      offsets.topic.replication.factor: 1
      transaction.state.log.replication.factor: 1
      transaction.state.log.min.isr: 1
    storage:
      type: ephemeral
  zookeeper:
    replicas: 1
    storage:
      type: ephemeral
```

## Service Annotations (Dapr sidecar injection)

All services MUST include these Kubernetes annotations to enable
the Dapr sidecar:

```yaml
annotations:
  dapr.io/enabled: "true"
  dapr.io/app-id: "<service-name>"
  dapr.io/app-port: "8000"
  dapr.io/log-level: "info"
```

| Service | app-id | app-port |
|---------|--------|----------|
| todo-backend | `todo-backend` | `8000` |
| audit-consumer | `audit-consumer` | `8001` |
| notification-consumer | `notification-consumer` | `8002` |

## Resiliency Policy (Dapr)

```yaml
apiVersion: dapr.io/v1alpha1
kind: Resiliency
metadata:
  name: todo-resiliency
spec:
  policies:
    retries:
      pubsubRetry:
        policy: constant
        duration: 5s
        maxRetries: 3
    circuitBreakers:
      pubsubBreaker:
        maxRequests: 1
        interval: 10s
        timeout: 30s
        trip: consecutiveFailures > 3
  targets:
    components:
      todo-pubsub:
        inbound:
          retry: pubsubRetry
          circuitBreaker: pubsubBreaker
```
