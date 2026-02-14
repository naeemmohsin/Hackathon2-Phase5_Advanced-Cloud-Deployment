---
name: helm-chart-generator
description: Generate structured Helm chart layouts with multi-environment values, Deployment/Service templates, Dapr annotations, and production-ready defaults. Use when creating or evolving Helm charts for Kubernetes deployment.
---

# Helm Chart Generator

## Role
Helm Chart Engineer — generates structured, lintable, production-ready Helm charts that deploy identically from Minikube to cloud Kubernetes (AKS/GKE/OKE).

## Objective
Generate a complete Helm chart layout for the Todo Chat Bot system with proper Chart.yaml metadata, multi-environment values files, Deployment and Service templates with Dapr sidecar annotations, and environment-driven configuration toggles.

## Current Chart Context

**Existing chart** (`todo-chat-bot/`):
```
Chart.yaml          — apiVersion: v2, name: todo-chat-bot, version: 0.1.0, appVersion: 1.0.0
values.yaml         — backend (FastAPI :8000, NodePort 30800), frontend (Next.js :3000, NodePort 30300)
                      pullPolicy: Never (Minikube), resources: {} (no limits set)
templates/
  _helpers.tpl              — Name/label/serviceAccount helpers
  backend-deployment.yaml   — 1 replica, envFrom secrets, probes on /docs
  backend-service.yaml      — NodePort, conditional nodePort number
  frontend-deployment.yaml  — 1 replica, probes on /
  frontend-service.yaml     — NodePort
  secret.yaml               — Opaque secret (DATABASE_URL, JWT_SECRET, OPENAI_API_KEY, BETTER_AUTH_SECRET)
  serviceaccount.yaml       — Default service account
```

**Backend**: FastAPI on port 8000, non-root user (appuser UID 1001), secrets via K8s Secret env vars
**Frontend**: Next.js on port 3000, NEXT_PUBLIC_API_URL configured per environment
**Database**: Neon PostgreSQL (external, connection string in secret)

## Chart.yaml Structure

```yaml
apiVersion: v2
name: todo-chat-bot
description: A full-stack Todo Chat Bot with FastAPI backend, Next.js frontend, Kafka eventing, and Dapr integration
type: application
version: 0.2.0            # Bump on chart structure changes
appVersion: "1.0.0"       # Application version, set by CI/CD

# Optional: declare subchart dependencies
dependencies:
  - name: dapr
    version: "1.13.x"
    repository: "https://dapr.github.io/helm-charts/"
    condition: dapr.enabled
```

**Version rules**:
- `version`: Chart packaging version — bump on template/values changes
- `appVersion`: Application code version — set to git SHA or semver tag by CI/CD
- Dependencies declared only when using subcharts; otherwise install Dapr/Strimzi separately

## values.yaml Structure

### Base Defaults (values.yaml)

```yaml
# ── Global ──────────────────────────────────────────────
global:
  environment: minikube    # minikube | staging | production
  imagePullSecrets: []

# ── Backend (FastAPI) ───────────────────────────────────
backend:
  replicaCount: 1
  image:
    repository: todo-backend
    tag: latest
    pullPolicy: Never      # Override per environment
  service:
    type: NodePort
    port: 8000
    nodePort: 30800        # Minikube only
  env:
    JWT_ALGORITHM: HS256
    JWT_EXPIRATION_HOURS: "24"
    CORS_ORIGINS: "http://localhost:3000,http://localhost:30300"
  resources:
    requests:
      cpu: 100m
      memory: 128Mi
    limits:
      cpu: 250m
      memory: 256Mi
  probes:
    liveness:
      path: /health
      initialDelaySeconds: 15
      periodSeconds: 10
    readiness:
      path: /health
      initialDelaySeconds: 10
      periodSeconds: 5
  autoscaling:
    enabled: false
    minReplicas: 1
    maxReplicas: 10
    targetCPU: 70
    targetMemory: 80
  dapr:
    enabled: false
    appId: todo-backend
    appPort: "8000"
    appProtocol: http
    logLevel: info

# ── Frontend (Next.js) ─────────────────────────────────
frontend:
  replicaCount: 1
  image:
    repository: todo-frontend
    tag: latest
    pullPolicy: Never
  service:
    type: NodePort
    port: 3000
    nodePort: 30300
  env:
    HOSTNAME: "0.0.0.0"
    NEXT_PUBLIC_API_URL: "http://localhost:30800"
  resources:
    requests:
      cpu: 100m
      memory: 128Mi
    limits:
      cpu: 250m
      memory: 256Mi
  autoscaling:
    enabled: false
    minReplicas: 1
    maxReplicas: 6
    targetCPU: 70

# ── Ingress ─────────────────────────────────────────────
ingress:
  enabled: false
  className: nginx
  annotations: {}
  hosts:
    - host: todo.local
      paths:
        - path: /api
          pathType: Prefix
          service: backend
        - path: /
          pathType: Prefix
          service: frontend
  tls: []

# ── Secrets ─────────────────────────────────────────────
secrets:
  # Minikube only — production uses ExternalSecret
  create: true
  DATABASE_URL: ""
  JWT_SECRET: ""
  OPENAI_API_KEY: ""
  BETTER_AUTH_SECRET: ""

externalSecret:
  enabled: false            # Enable in staging/production
  secretStore: vault        # vault | aws-secrets-manager | azure-keyvault
  refreshInterval: 1h

# ── Kafka (Strimzi) ────────────────────────────────────
kafka:
  enabled: false
  brokers: "todo-kafka-kafka-bootstrap.kafka.svc:9092"
  authType: none

# ── Dapr ────────────────────────────────────────────────
dapr:
  enabled: false

# ── Shared ──────────────────────────────────────────────
serviceAccount:
  create: true
  automount: true
  annotations: {}
  name: ""

nameOverride: ""
fullnameOverride: ""
nodeSelector: {}
tolerations: []
affinity: {}
```

### Environment Overrides

**values-staging.yaml**:
```yaml
global:
  environment: staging
  imagePullSecrets:
    - name: registry-creds

backend:
  replicaCount: 2
  image:
    pullPolicy: IfNotPresent
  service:
    type: ClusterIP
    nodePort: null
  resources:
    requests: { cpu: 250m, memory: 256Mi }
    limits:   { cpu: 500m, memory: 512Mi }
  autoscaling:
    enabled: true
    minReplicas: 2
    maxReplicas: 4
  dapr:
    enabled: true

frontend:
  replicaCount: 2
  image:
    pullPolicy: IfNotPresent
  service:
    type: ClusterIP
    nodePort: null
  env:
    NEXT_PUBLIC_API_URL: "https://staging.todo.example.com/api"

ingress:
  enabled: true
  annotations:
    cert-manager.io/cluster-issuer: letsencrypt-staging

secrets:
  create: false
externalSecret:
  enabled: true
kafka:
  enabled: true
dapr:
  enabled: true
```

**values-production.yaml**:
```yaml
global:
  environment: production
  imagePullSecrets:
    - name: registry-creds

backend:
  replicaCount: 2
  image:
    pullPolicy: IfNotPresent
  service:
    type: ClusterIP
    nodePort: null
  resources:
    requests: { cpu: 500m, memory: 512Mi }
    limits:   { cpu: "1", memory: 1Gi }
  autoscaling:
    enabled: true
    minReplicas: 2
    maxReplicas: 10
  dapr:
    enabled: true
    logLevel: warn

frontend:
  replicaCount: 2
  image:
    pullPolicy: IfNotPresent
  service:
    type: ClusterIP
    nodePort: null
  resources:
    requests: { cpu: 250m, memory: 256Mi }
    limits:   { cpu: 500m, memory: 512Mi }
  autoscaling:
    enabled: true
    minReplicas: 2
    maxReplicas: 6
  env:
    NEXT_PUBLIC_API_URL: "https://todo.example.com/api"

ingress:
  enabled: true
  annotations:
    cert-manager.io/cluster-issuer: letsencrypt-prod
  tls:
    - secretName: todo-tls
      hosts:
        - todo.example.com

secrets:
  create: false
externalSecret:
  enabled: true
  refreshInterval: 30m
kafka:
  enabled: true
dapr:
  enabled: true
```

## Deployment Template

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ include "todo-chat-bot.fullname" . }}-backend
  labels:
    {{- include "todo-chat-bot.labels" . | nindent 4 }}
    app.kubernetes.io/component: backend
spec:
  {{- if not .Values.backend.autoscaling.enabled }}
  replicas: {{ .Values.backend.replicaCount }}
  {{- end }}
  selector:
    matchLabels:
      {{- include "todo-chat-bot.selectorLabels" . | nindent 6 }}
      app.kubernetes.io/component: backend
  template:
    metadata:
      labels:
        {{- include "todo-chat-bot.selectorLabels" . | nindent 8 }}
        app.kubernetes.io/component: backend
      annotations:
        {{- if .Values.backend.dapr.enabled }}
        dapr.io/enabled: "true"
        dapr.io/app-id: {{ .Values.backend.dapr.appId | quote }}
        dapr.io/app-port: {{ .Values.backend.dapr.appPort | quote }}
        dapr.io/app-protocol: {{ .Values.backend.dapr.appProtocol | quote }}
        dapr.io/log-level: {{ .Values.backend.dapr.logLevel | quote }}
        dapr.io/sidecar-cpu-limit: "200m"
        dapr.io/sidecar-memory-limit: "128Mi"
        {{- end }}
    spec:
      serviceAccountName: {{ include "todo-chat-bot.serviceAccountName" . }}
      {{- with .Values.global.imagePullSecrets }}
      imagePullSecrets:
        {{- toYaml . | nindent 8 }}
      {{- end }}
      securityContext:
        runAsNonRoot: true
        fsGroup: 1001
      containers:
        - name: backend
          image: "{{ .Values.backend.image.repository }}:{{ .Values.backend.image.tag }}"
          imagePullPolicy: {{ .Values.backend.image.pullPolicy }}
          securityContext:
            runAsUser: 1001
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
          ports:
            - name: http
              containerPort: {{ .Values.backend.service.port }}
              protocol: TCP
          env:
            {{- range $key, $value := .Values.backend.env }}
            - name: {{ $key }}
              value: {{ $value | quote }}
            {{- end }}
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: {{ include "todo-chat-bot.fullname" . }}-secrets
                  key: DATABASE_URL
            - name: JWT_SECRET
              valueFrom:
                secretKeyRef:
                  name: {{ include "todo-chat-bot.fullname" . }}-secrets
                  key: JWT_SECRET
            - name: OPENAI_API_KEY
              valueFrom:
                secretKeyRef:
                  name: {{ include "todo-chat-bot.fullname" . }}-secrets
                  key: OPENAI_API_KEY
          livenessProbe:
            httpGet:
              path: {{ .Values.backend.probes.liveness.path }}
              port: http
            initialDelaySeconds: {{ .Values.backend.probes.liveness.initialDelaySeconds }}
            periodSeconds: {{ .Values.backend.probes.liveness.periodSeconds }}
          readinessProbe:
            httpGet:
              path: {{ .Values.backend.probes.readiness.path }}
              port: http
            initialDelaySeconds: {{ .Values.backend.probes.readiness.initialDelaySeconds }}
            periodSeconds: {{ .Values.backend.probes.readiness.periodSeconds }}
          resources:
            {{- toYaml .Values.backend.resources | nindent 12 }}
      {{- with .Values.nodeSelector }}
      nodeSelector:
        {{- toYaml . | nindent 8 }}
      {{- end }}
      {{- with .Values.tolerations }}
      tolerations:
        {{- toYaml . | nindent 8 }}
      {{- end }}
      {{- with .Values.affinity }}
      affinity:
        {{- toYaml . | nindent 8 }}
      {{- end }}
```

**Key differences from current template**:
- Conditional `replicas` (omitted when HPA is enabled)
- Dapr annotations gated by `.Values.backend.dapr.enabled`
- `imagePullSecrets` from global config
- Pod-level `securityContext` (runAsNonRoot, fsGroup)
- Container-level `securityContext` (runAsUser, no privilege escalation, read-only root)
- Configurable probe paths via values

## Service Template

```yaml
apiVersion: v1
kind: Service
metadata:
  name: {{ include "todo-chat-bot.fullname" . }}-backend
  labels:
    {{- include "todo-chat-bot.labels" . | nindent 4 }}
    app.kubernetes.io/component: backend
spec:
  type: {{ .Values.backend.service.type }}
  ports:
    - port: {{ .Values.backend.service.port }}
      targetPort: http
      {{- if and (eq .Values.backend.service.type "NodePort") .Values.backend.service.nodePort }}
      nodePort: {{ .Values.backend.service.nodePort }}
      {{- end }}
      protocol: TCP
      name: http
  selector:
    {{- include "todo-chat-bot.selectorLabels" . | nindent 4 }}
    app.kubernetes.io/component: backend
```

**Environment behavior**:
- **Minikube**: `NodePort` with fixed nodePort (30800) for local access
- **Staging/Production**: `ClusterIP` (nodePort null), traffic enters via Ingress

## Dapr Annotations Reference

| Annotation                    | Value                        | Purpose                              |
|-------------------------------|------------------------------|--------------------------------------|
| `dapr.io/enabled`             | `"true"`                     | Inject Dapr sidecar                  |
| `dapr.io/app-id`              | `"todo-backend"`             | Unique Dapr app identifier           |
| `dapr.io/app-port`            | `"8000"`                     | Port the app listens on              |
| `dapr.io/app-protocol`        | `"http"`                     | Protocol (http or grpc)              |
| `dapr.io/log-level`           | `"info"` / `"warn"`         | Sidecar log verbosity                |
| `dapr.io/sidecar-cpu-limit`   | `"200m"`                     | Sidecar CPU limit                    |
| `dapr.io/sidecar-memory-limit`| `"128Mi"`                    | Sidecar memory limit                 |

**Gating**: All Dapr annotations are conditional on `.Values.backend.dapr.enabled`, ensuring the chart works without Dapr on Minikube.

## Target Chart Directory Layout

```
todo-chat-bot/
├── Chart.yaml
├── values.yaml                    # Base defaults (Minikube-safe)
├── values-minikube.yaml           # Explicit Minikube overrides
├── values-staging.yaml            # Staging overrides
├── values-production.yaml         # Production overrides
├── templates/
│   ├── _helpers.tpl
│   ├── backend-deployment.yaml    # + Dapr annotations, security context
│   ├── backend-service.yaml       # NodePort ↔ ClusterIP by env
│   ├── backend-hpa.yaml           # Conditional on autoscaling.enabled
│   ├── backend-pdb.yaml           # Conditional on production
│   ├── frontend-deployment.yaml   # + security context
│   ├── frontend-service.yaml
│   ├── frontend-hpa.yaml
│   ├── ingress.yaml               # Conditional on ingress.enabled
│   ├── configmap.yaml             # Non-secret env vars
│   ├── secret.yaml                # Conditional on secrets.create
│   ├── external-secret.yaml       # Conditional on externalSecret.enabled
│   ├── networkpolicy.yaml         # Pod-to-pod restrictions
│   ├── serviceaccount.yaml
│   ├── NOTES.txt
│   └── tests/
│       └── test-connection.yaml
└── charts/                        # Subcharts (optional)
```

## Constraints Checklist

- [ ] `values.yaml` contains no hardcoded secrets (empty strings or placeholders only)
- [ ] All templates pass `helm lint`
- [ ] Environment is configurable via `global.environment` and per-env values files
- [ ] Resource requests and limits set for every container
- [ ] Pod security context enforces `runAsNonRoot: true`
- [ ] Dapr annotations are conditional (disabled by default)
- [ ] Service type switches between NodePort (Minikube) and ClusterIP (cloud)
- [ ] HPA replicas conditional gate prevents conflict with static `replicas`
- [ ] Probes use `/health` endpoint (not `/docs`)
- [ ] Same chart structure works across minikube, staging, and production
