# Quickstart: Production Deployment Testing

**Feature**: 009-production-deployment
**Date**: 2026-02-14

## Prerequisites

- Docker Desktop (or docker + docker-compose)
- Minikube >= 1.30 with at least 8GB memory, 4 CPUs
- Helm >= 3.12
- kubectl >= 1.27
- Strimzi Kafka operator installed in `kafka` namespace
- Dapr CLI + Dapr initialized on cluster (`dapr init -k`)

## Local Deployment (Minikube)

### 1. Start Minikube

```bash
minikube start --memory=8192 --cpus=4 --driver=docker
```

### 2. Install Prerequisites

```bash
# Strimzi Kafka operator
kubectl create namespace kafka
kubectl apply -f https://strimzi.io/install/latest?namespace=kafka -n kafka

# Wait for operator
kubectl wait --for=condition=ready pod -l name=strimzi-cluster-operator -n kafka --timeout=120s

# Deploy Kafka cluster
kubectl apply -f - <<EOF
apiVersion: kafka.strimzi.io/v1beta2
kind: Kafka
metadata:
  name: kafka-cluster
  namespace: kafka
spec:
  kafka:
    replicas: 1
    listeners:
      - name: plain
        port: 9092
        type: internal
        tls: false
    storage:
      type: ephemeral
  zookeeper:
    replicas: 1
    storage:
      type: ephemeral
EOF

# Wait for Kafka
kubectl wait --for=condition=ready pod -l strimzi.io/name=kafka-cluster-kafka -n kafka --timeout=300s

# Install Dapr
dapr init -k --wait
```

### 3. Build Images (Minikube Docker)

```bash
# Point docker to Minikube's daemon
eval $(minikube docker-env)

# Build all images
docker build -t todo-backend:latest ./backend
docker build -t todo-frontend:latest ./frontend
docker build -t audit-consumer:latest ./services/audit-consumer
docker build -t notification-consumer:latest ./services/notification-consumer
docker build -t reminder-scheduler:latest ./services/reminder-scheduler
```

### 4. Deploy via Helm

```bash
helm install todo-chat-bot ./todo-chat-bot
```

### 5. Verify

```bash
# Check all pods are running
kubectl get pods

# Test backend health
curl http://$(minikube ip):30800/health

# Test frontend
curl http://$(minikube ip):30300

# Create a task and verify audit consumer logs
curl -X POST http://$(minikube ip):30800/tasks \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <jwt-token>" \
  -d '{"title": "Test task"}'

# Check audit consumer received event
kubectl logs deployment/todo-chat-bot-audit-consumer | tail -5
```

## Cloud Deployment

### 1. Build and Push Images

```bash
# Tag with git SHA
SHA=$(git rev-parse --short HEAD)

docker build -t ghcr.io/<owner>/todo-backend:$SHA ./backend
docker build -t ghcr.io/<owner>/todo-frontend:$SHA ./frontend
docker build -t ghcr.io/<owner>/audit-consumer:$SHA ./services/audit-consumer
docker build -t ghcr.io/<owner>/notification-consumer:$SHA ./services/notification-consumer
docker build -t ghcr.io/<owner>/reminder-scheduler:$SHA ./services/reminder-scheduler

# Push all
for svc in todo-backend todo-frontend audit-consumer notification-consumer reminder-scheduler; do
  docker push ghcr.io/<owner>/$svc:$SHA
done
```

### 2. Create Secrets in Cluster

```bash
kubectl create secret generic todo-chat-bot-secrets \
  --from-literal=DATABASE_URL='<production-db-url>' \
  --from-literal=JWT_SECRET='<production-jwt-secret>' \
  --from-literal=OPENAI_API_KEY='<production-api-key>' \
  --from-literal=BETTER_AUTH_SECRET='<production-auth-secret>'
```

### 3. Deploy with Production Values

```bash
helm upgrade --install todo-chat-bot ./todo-chat-bot \
  -f todo-chat-bot/values-production.yaml \
  --set backend.image.tag=$SHA \
  --set frontend.image.tag=$SHA \
  --set auditConsumer.image.tag=$SHA \
  --set notificationConsumer.image.tag=$SHA \
  --set reminderScheduler.image.tag=$SHA
```

### 4. Verify

```bash
# Check all pods
kubectl get pods

# Check ingress
kubectl get ingress

# Check HPA
kubectl get hpa

# Check TLS
curl -v https://todo.example.com/api/health
```

## Rollback

```bash
# List history
helm history todo-chat-bot

# Rollback to previous
helm rollback todo-chat-bot

# Verify rollback (must complete within 60s)
kubectl rollout status deployment/todo-chat-bot-backend --timeout=60s
```

## Troubleshooting

| Symptom | Cause | Fix |
|---------|-------|-----|
| Pod in `ImagePullBackOff` | Wrong pullPolicy or registry auth | Check `image.pullPolicy` and registry credentials |
| Pod in `CrashLoopBackOff` | Missing env vars or DB unreachable | Check `kubectl logs <pod>` and secrets |
| Kafka topic not created | Strimzi not installed | Install Strimzi operator first |
| Dapr sidecar not injecting | Dapr not initialized | Run `dapr init -k` |
| HPA not scaling | Metrics server missing | Install `minikube addons enable metrics-server` |
