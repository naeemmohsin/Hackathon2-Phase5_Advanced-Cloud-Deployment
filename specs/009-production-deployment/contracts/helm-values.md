# Contract: Helm Values Schema

**Feature**: 009-production-deployment
**Date**: 2026-02-14

## values.yaml (local/Minikube) — Extensions

The following sections are **added** to the existing `values.yaml`:

### Resource Limits (all services)

```yaml
backend:
  resources:
    requests:
      cpu: "100m"
      memory: "128Mi"
    limits:
      cpu: "500m"
      memory: "512Mi"

frontend:
  resources:
    requests:
      cpu: "100m"
      memory: "128Mi"
    limits:
      cpu: "300m"
      memory: "256Mi"

auditConsumer:
  resources:
    requests:
      cpu: "50m"
      memory: "64Mi"
    limits:
      cpu: "200m"
      memory: "256Mi"

notificationConsumer:
  resources:
    requests:
      cpu: "50m"
      memory: "64Mi"
    limits:
      cpu: "200m"
      memory: "256Mi"

reminderScheduler:
  resources:
    requests:
      cpu: "50m"
      memory: "64Mi"
    limits:
      cpu: "200m"
      memory: "256Mi"
```

### Ingress (disabled for local)

```yaml
ingress:
  enabled: false
  className: ""
  annotations: {}
  hosts: []
  tls: []
```

### Autoscaling (disabled for local)

```yaml
autoscaling:
  backend:
    enabled: false
    minReplicas: 1
    maxReplicas: 10
    targetCPUUtilizationPercentage: 70
```

### Network Policy (disabled for local)

```yaml
networkPolicy:
  enabled: false
```

### Secrets creation flag

```yaml
secrets:
  createFromValues: true   # true for local, false for production
  DATABASE_URL: "..."
  JWT_SECRET: "..."
  OPENAI_API_KEY: "..."
  BETTER_AUTH_SECRET: "..."
```

---

## values-production.yaml (cloud) — New File

```yaml
# Production overrides — layer on top of values.yaml
backend:
  replicaCount: 2
  image:
    repository: ghcr.io/OWNER/todo-backend
    tag: ""    # Set by CI/CD
    pullPolicy: IfNotPresent
  service:
    type: ClusterIP    # Behind ingress, not NodePort
  resources:
    requests:
      cpu: "200m"
      memory: "256Mi"
    limits:
      cpu: "1000m"
      memory: "1Gi"

frontend:
  replicaCount: 2
  image:
    repository: ghcr.io/OWNER/todo-frontend
    tag: ""
    pullPolicy: IfNotPresent
  service:
    type: ClusterIP
  resources:
    requests:
      cpu: "100m"
      memory: "128Mi"
    limits:
      cpu: "500m"
      memory: "512Mi"

auditConsumer:
  replicaCount: 2
  image:
    repository: ghcr.io/OWNER/audit-consumer
    tag: ""
    pullPolicy: IfNotPresent
  resources:
    requests:
      cpu: "100m"
      memory: "128Mi"
    limits:
      cpu: "500m"
      memory: "512Mi"

notificationConsumer:
  replicaCount: 2
  image:
    repository: ghcr.io/OWNER/notification-consumer
    tag: ""
    pullPolicy: IfNotPresent
  resources:
    requests:
      cpu: "100m"
      memory: "128Mi"
    limits:
      cpu: "500m"
      memory: "512Mi"

reminderScheduler:
  replicaCount: 1    # Singleton scheduler
  image:
    repository: ghcr.io/OWNER/reminder-scheduler
    tag: ""
    pullPolicy: IfNotPresent
  resources:
    requests:
      cpu: "100m"
      memory: "128Mi"
    limits:
      cpu: "300m"
      memory: "256Mi"

ingress:
  enabled: true
  className: nginx
  annotations:
    cert-manager.io/cluster-issuer: letsencrypt-prod
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
  hosts:
    - host: todo.example.com
      paths:
        - path: /api
          pathType: Prefix
          service: backend
          port: 8000
        - path: /
          pathType: Prefix
          service: frontend
          port: 3000
  tls:
    - secretName: todo-tls
      hosts:
        - todo.example.com

autoscaling:
  backend:
    enabled: true
    minReplicas: 2
    maxReplicas: 10
    targetCPUUtilizationPercentage: 70

networkPolicy:
  enabled: true

secrets:
  createFromValues: false    # Secrets pre-created in cluster

kafka:
  topicReplicas: 3    # HA in production
```

## Validation Rules

- `secrets.createFromValues: false` in production — secrets MUST be pre-created
- `image.pullPolicy` MUST be `IfNotPresent` or `Always` in production
- `service.type` MUST be `ClusterIP` when ingress is enabled
- `ingress.tls` MUST be configured when `ingress.enabled: true`
- `autoscaling.*.minReplicas` MUST be >= 2 for HA services
- `kafka.topicReplicas` MUST be >= 3 for production durability
