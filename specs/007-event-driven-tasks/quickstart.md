# Quickstart: Event-Driven Task Architecture

**Feature**: 007-event-driven-tasks
**Date**: 2026-02-14

## Prerequisites

- Docker Desktop running
- Minikube installed and started (`minikube start --memory=4096 --cpus=2`)
- Helm 3.x installed
- Dapr CLI installed (`dapr init -k`)
- kubectl configured for Minikube context

## 1. Deploy Kafka (Strimzi)

```bash
# Install Strimzi operator
kubectl create namespace kafka
kubectl apply -f https://strimzi.io/install/latest?namespace=kafka -n kafka

# Wait for operator
kubectl wait --for=condition=ready pod -l name=strimzi-cluster-operator -n kafka --timeout=120s

# Deploy single-node Kafka cluster
kubectl apply -f - <<EOF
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
EOF

# Wait for Kafka to be ready
kubectl wait kafka/kafka-cluster --for=condition=Ready -n kafka --timeout=300s
```

## 2. Create Kafka Topic

```bash
kubectl apply -f - <<EOF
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
EOF
```

## 3. Install Dapr on Minikube

```bash
# Initialize Dapr in Kubernetes
dapr init -k

# Verify Dapr is running
dapr status -k
```

## 4. Deploy Dapr Pub/Sub Component

```bash
kubectl apply -f - <<EOF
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
EOF
```

## 5. Build and Deploy Services

```bash
# Point Docker to Minikube
eval $(minikube docker-env)

# Build backend with event publishing
docker build -t todo-backend:latest ./backend

# Build audit consumer
docker build -t audit-consumer:latest ./services/audit-consumer

# Build notification consumer
docker build -t notification-consumer:latest ./services/notification-consumer

# Deploy via Helm
helm upgrade --install todo-app ./todo-chat-bot \
  -f ./todo-chat-bot/values.yaml \
  --set backend.image.pullPolicy=Never \
  --set auditConsumer.image.pullPolicy=Never \
  --set notificationConsumer.image.pullPolicy=Never
```

## 6. Verify Event Pipeline

```bash
# Port-forward the backend
kubectl port-forward svc/todo-backend 8000:8000

# Create a task (triggers TaskCreated event)
curl -X POST http://localhost:8000/tasks \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <your-jwt-token>" \
  -d '{"title": "Test event pipeline"}'

# Check audit consumer logs
kubectl logs -l app=audit-consumer --tail=20

# Expected log: "Processed TaskCreated event for task <task-id>"
```

## 7. Verify Idempotency

```bash
# Check audit records in the database
# Connect to the Neon DB and query:
# SELECT * FROM audit_record ORDER BY received_at DESC LIMIT 5;

# Verify no duplicate records exist:
# SELECT event_id, COUNT(*) FROM audit_record GROUP BY event_id HAVING COUNT(*) > 1;
# Expected: 0 rows (no duplicates)
```

## Troubleshooting

| Symptom | Check |
|---------|-------|
| Events not published | `kubectl logs <backend-pod> -c daprd` — check sidecar logs |
| Consumer not receiving | `kubectl get components` — verify `todo-pubsub` exists |
| Kafka not ready | `kubectl get kafka -n kafka` — check cluster status |
| Dapr sidecar not injected | Verify pod annotations include `dapr.io/enabled: "true"` |
| Duplicate audit records | Check `processed_event` table — unique constraint should prevent |

## Service Endpoints (after deployment)

| Service | Internal URL | Health |
|---------|-------------|--------|
| Backend | `http://todo-backend:8000` | `GET /health` |
| Audit Consumer | `http://audit-consumer:8001` | `GET /health` |
| Notification Consumer | `http://notification-consumer:8002` | `GET /health` |
| Kafka Bootstrap | `kafka-cluster-kafka-bootstrap.kafka.svc.cluster.local:9092` | N/A |
| Dapr Sidecar | `http://localhost:3500` (per-pod) | `GET /v1.0/healthz` |
