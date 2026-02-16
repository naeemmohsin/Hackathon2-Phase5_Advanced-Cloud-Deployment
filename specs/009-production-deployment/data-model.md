# Data Model: Production Deployment

**Feature**: 009-production-deployment
**Date**: 2026-02-14

## Overview

This spec is primarily infrastructure — no new database entities. The "entities"
are Kubernetes resources, CI/CD definitions, and configuration files.

## Entity 1: Helm Values (Configuration)

Two files differentiate local and production environments.

### values.yaml (local/Minikube)

```yaml
# Existing — extended with resource limits
backend:
  replicaCount: 1
  image:
    pullPolicy: Never
  resources:
    requests: { cpu: "100m", memory: "128Mi" }
    limits: { cpu: "500m", memory: "512Mi" }

# Similar pattern for all 5 services
```

### values-production.yaml (cloud)

```yaml
backend:
  replicaCount: 2
  image:
    repository: ghcr.io/<org>/todo-backend
    tag: ""          # Set by CI/CD pipeline (git SHA)
    pullPolicy: IfNotPresent
  resources:
    requests: { cpu: "200m", memory: "256Mi" }
    limits: { cpu: "1000m", memory: "1Gi" }

ingress:
  enabled: true
  className: nginx
  hosts:
    - host: todo.example.com
      paths:
        - path: /api
          service: backend
        - path: /
          service: frontend
  tls:
    - secretName: todo-tls
      hosts: [todo.example.com]

autoscaling:
  backend:
    enabled: true
    minReplicas: 2
    maxReplicas: 10
    targetCPUUtilizationPercentage: 70

networkPolicy:
  enabled: true

secrets:
  # In production, secrets are pre-created in cluster (not in values)
  createFromValues: false
```

**Relationship**: Consumed by all Helm templates; overrides values.yaml.

## Entity 2: CI/CD Pipeline (GitHub Actions)

```yaml
File: .github/workflows/ci-cd.yml
Trigger: push (main, feature branches)
Jobs:
  - build: Build all 5 Docker images, tag with git SHA
  - test: Run backend pytest, frontend lint
  - scan: Trivy vulnerability scan on all images
  - push: Push images to GHCR (main branch only)
  - deploy: Helm upgrade to target cluster (main branch only)
Secrets:
  - GHCR_TOKEN (GitHub token)
  - KUBE_CONFIG (base64-encoded kubeconfig)
  - DATABASE_URL, JWT_SECRET, OPENAI_API_KEY (app secrets)
```

**Relationship**: Produces container images; deploys Helm chart.

## Entity 3: HorizontalPodAutoscaler

```yaml
File: todo-chat-bot/templates/hpa.yaml
Target: backend Deployment
Metric: CPU utilization
Threshold: 70%
Min replicas: 2
Max replicas: 10
Enabled: conditional via values
```

**Relationship**: References backend Deployment; controlled by values.

## Entity 4: Ingress

```yaml
File: todo-chat-bot/templates/ingress.yaml
Controller: nginx
TLS: cert-manager annotation
Hosts: configurable via values
Paths:
  - /api → backend service
  - / → frontend service
Enabled: conditional via values (disabled for Minikube by default)
```

**Relationship**: Routes external traffic to backend and frontend services.

## Entity 5: NetworkPolicy

```yaml
File: todo-chat-bot/templates/network-policy.yaml
Default: deny-all ingress
Rules:
  - frontend: allow from ingress controller
  - backend: allow from ingress controller + frontend
  - audit-consumer: allow from Dapr sidecar only
  - notification-consumer: allow from Dapr sidecar only
  - reminder-scheduler: allow from Dapr sidecar only
Enabled: conditional via values
```

**Relationship**: Restricts pod-to-pod communication.

## Entity 6: Docker Images (Optimized)

| Service | Base Image | Stages | Target Size | User |
|---------|-----------|--------|-------------|------|
| backend | python:3.11-slim-bookworm | 2 (builder + runtime) | <200MB | appuser:1001 |
| frontend | node:18-alpine | 3 (deps + builder + runner) | <300MB | nextjs:1001 |
| audit-consumer | python:3.11-slim-bookworm | 2 | <150MB | appuser:1001 |
| notification-consumer | python:3.11-slim-bookworm | 2 | <150MB | appuser:1001 |
| reminder-scheduler | python:3.11-slim-bookworm | 2 | <150MB | appuser:1001 |
