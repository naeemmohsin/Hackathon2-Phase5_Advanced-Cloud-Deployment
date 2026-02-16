# Contract: Kubernetes Resource Templates

**Feature**: 009-production-deployment
**Date**: 2026-02-14

## 1. Ingress (`templates/ingress.yaml`)

```yaml
{{- if .Values.ingress.enabled }}
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: {{ include "todo-chat-bot.fullname" . }}
  labels:
    {{- include "todo-chat-bot.labels" . | nindent 4 }}
  {{- with .Values.ingress.annotations }}
  annotations:
    {{- toYaml . | nindent 4 }}
  {{- end }}
spec:
  {{- if .Values.ingress.className }}
  ingressClassName: {{ .Values.ingress.className }}
  {{- end }}
  {{- if .Values.ingress.tls }}
  tls:
    {{- range .Values.ingress.tls }}
    - secretName: {{ .secretName }}
      hosts:
        {{- range .hosts }}
        - {{ . | quote }}
        {{- end }}
    {{- end }}
  {{- end }}
  rules:
    {{- range .Values.ingress.hosts }}
    - host: {{ .host | quote }}
      http:
        paths:
          {{- range .paths }}
          - path: {{ .path }}
            pathType: {{ .pathType | default "Prefix" }}
            backend:
              service:
                name: {{ include "todo-chat-bot.fullname" $ }}-{{ .service }}
                port:
                  number: {{ .port }}
          {{- end }}
    {{- end }}
{{- end }}
```

**Conditional**: Only created when `ingress.enabled: true`
**Dependencies**: NGINX ingress controller, cert-manager (for TLS)

## 2. HorizontalPodAutoscaler (`templates/hpa.yaml`)

```yaml
{{- if .Values.autoscaling.backend.enabled }}
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: {{ include "todo-chat-bot.fullname" . }}-backend
  labels:
    {{- include "todo-chat-bot.labels" . | nindent 4 }}
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: {{ include "todo-chat-bot.fullname" . }}-backend
  minReplicas: {{ .Values.autoscaling.backend.minReplicas }}
  maxReplicas: {{ .Values.autoscaling.backend.maxReplicas }}
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: {{ .Values.autoscaling.backend.targetCPUUtilizationPercentage }}
{{- end }}
```

**Conditional**: Only created when `autoscaling.backend.enabled: true`
**Dependencies**: Metrics Server installed on cluster

## 3. NetworkPolicy (`templates/network-policy.yaml`)

```yaml
{{- if .Values.networkPolicy.enabled }}
# Default deny all ingress
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: {{ include "todo-chat-bot.fullname" . }}-default-deny
spec:
  podSelector:
    matchLabels:
      {{- include "todo-chat-bot.selectorLabels" . | nindent 6 }}
  policyTypes:
    - Ingress
---
# Allow ingress to backend from ingress controller
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: {{ include "todo-chat-bot.fullname" . }}-allow-backend
spec:
  podSelector:
    matchLabels:
      {{- include "todo-chat-bot.selectorLabels" . | nindent 6 }}
      app.kubernetes.io/component: backend
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: ingress-nginx
      ports:
        - port: 8000
    - from:
        - podSelector:
            matchLabels:
              app.kubernetes.io/component: frontend
      ports:
        - port: 8000
---
# Allow ingress to frontend from ingress controller
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: {{ include "todo-chat-bot.fullname" . }}-allow-frontend
spec:
  podSelector:
    matchLabels:
      {{- include "todo-chat-bot.selectorLabels" . | nindent 6 }}
      app.kubernetes.io/component: frontend
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: ingress-nginx
      ports:
        - port: 3000
---
# Allow consumers to receive from Dapr sidecar only
{{- range $consumer := list "audit-consumer" "notification-consumer" "reminder-scheduler" }}
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: {{ include "todo-chat-bot.fullname" $ }}-allow-{{ $consumer }}
spec:
  podSelector:
    matchLabels:
      {{- include "todo-chat-bot.selectorLabels" $ | nindent 6 }}
      app.kubernetes.io/component: {{ $consumer }}
  ingress:
    - from:
        - podSelector: {}    # Dapr sidecar is same pod
      ports:
        - port: {{ if eq $consumer "audit-consumer" }}8001{{ else if eq $consumer "notification-consumer" }}8002{{ else }}8003{{ end }}
---
{{- end }}
{{- end }}
```

**Conditional**: Only created when `networkPolicy.enabled: true`
**Dependencies**: Network plugin with NetworkPolicy support (Calico, Cilium)

## 4. Secret Template Update (`templates/secret.yaml`)

```yaml
{{- if .Values.secrets.createFromValues }}
apiVersion: v1
kind: Secret
metadata:
  name: {{ include "todo-chat-bot.fullname" . }}-secrets
  labels:
    {{- include "todo-chat-bot.labels" . | nindent 4 }}
type: Opaque
data:
  DATABASE_URL: {{ .Values.secrets.DATABASE_URL | b64enc | quote }}
  JWT_SECRET: {{ .Values.secrets.JWT_SECRET | b64enc | quote }}
  OPENAI_API_KEY: {{ .Values.secrets.OPENAI_API_KEY | b64enc | quote }}
  BETTER_AUTH_SECRET: {{ .Values.secrets.BETTER_AUTH_SECRET | b64enc | quote }}
{{- end }}
```

**Change**: Wrap existing secret.yaml with `createFromValues` conditional.
In production, secrets are pre-created manually or via ESO — not from values.
