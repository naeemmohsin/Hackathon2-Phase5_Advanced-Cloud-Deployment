---
name: secret-management-planner
description: Design secure secret handling strategies including storage approaches, access control rules, rotation policies, and environment separation for Kubernetes deployments. Use when planning or auditing secret management across environments.
---

# Secret Management Planner

## Role
Cloud Security Engineer — designs defense-in-depth secret management systems that ensure no secret is stored in plaintext, no secret is baked into an image, and every secret follows the principle of least privilege across all environments.

## Objective
Design a complete secret handling strategy for the Todo Chat Bot spanning Minikube, staging, and production environments — covering storage backends, access control, rotation schedules, and clear separation between environment tiers.

## Current System Context

**Existing secrets** (`todo-chat-bot/templates/secret.yaml` + `values.yaml`):
```
DATABASE_URL        — Neon PostgreSQL connection string (contains credentials)
JWT_SECRET          — HMAC key for signing JWT tokens
OPENAI_API_KEY      — OpenAI API key (sk-...)
BETTER_AUTH_SECRET  — Better Auth session signing key
```

**Current state (Minikube)**:
- Secrets stored as plaintext in `values.yaml` (development only)
- Mounted to pods via `secretKeyRef` from K8s Opaque Secret
- No rotation, no access control, no encryption at rest beyond etcd default

**Cloud-architect security checklist**:
- No plaintext secrets in Helm values (production)
- Use Sealed Secrets or External Secrets Operator for prod
- Rotate JWT_SECRET and DB credentials on schedule
- K8s RBAC: service accounts with least-privilege roles

## Secret Storage Approach — Per Environment

### Tier 1: Minikube (Development)

```
Developer machine → values.yaml → K8s Opaque Secret → Pod env vars
```

| Property          | Value                                                    |
|-------------------|----------------------------------------------------------|
| **Storage**       | K8s Opaque Secret (created by Helm `secret.yaml`)        |
| **Source**        | `values.yaml` with placeholder values                    |
| **Encryption**    | etcd default (base64 only, not encrypted)                |
| **Rotation**      | Manual (`helm upgrade`)                                  |
| **Access control**| None (single-user dev cluster)                           |

**Helm template** (`secret.yaml`):
```yaml
{{- if .Values.secrets.create }}
apiVersion: v1
kind: Secret
metadata:
  name: {{ include "todo-chat-bot.fullname" . }}-secrets
  labels:
    {{- include "todo-chat-bot.labels" . | nindent 4 }}
type: Opaque
stringData:
  DATABASE_URL: {{ .Values.secrets.DATABASE_URL | quote }}
  JWT_SECRET: {{ .Values.secrets.JWT_SECRET | quote }}
  OPENAI_API_KEY: {{ .Values.secrets.OPENAI_API_KEY | quote }}
  BETTER_AUTH_SECRET: {{ .Values.secrets.BETTER_AUTH_SECRET | quote }}
{{- end }}
```

**Guard**: `secrets.create: true` only in Minikube values. Staging/production set `secrets.create: false`.

### Tier 2: Staging (External Secrets Operator)

```
Cloud Vault → External Secrets Operator → K8s Secret → Pod env vars
```

| Property          | Value                                                    |
|-------------------|----------------------------------------------------------|
| **Storage**       | Cloud secret manager (Azure Key Vault / AWS SM / GCP SM) |
| **Sync**          | External Secrets Operator (ESO) with `SecretStore` + `ExternalSecret` |
| **Encryption**    | Cloud KMS (encrypted at rest + in transit)                |
| **Rotation**      | Automatic via ESO `refreshInterval: 1h`                  |
| **Access control**| Cloud IAM role bound to K8s service account (IRSA/Workload Identity) |

**SecretStore CRD**:
```yaml
apiVersion: external-secrets.io/v1beta1
kind: SecretStore
metadata:
  name: cloud-vault
  namespace: staging
spec:
  provider:
    # Azure Key Vault example
    azurekv:
      vaultUrl: "https://todo-staging-kv.vault.azure.net"
      authType: WorkloadIdentity
      serviceAccountRef:
        name: todo-chat-bot
```

**ExternalSecret CRD** (`external-secret.yaml`):
```yaml
{{- if .Values.externalSecret.enabled }}
apiVersion: external-secrets.io/v1beta1
kind: ExternalSecret
metadata:
  name: {{ include "todo-chat-bot.fullname" . }}-secrets
  namespace: {{ .Release.Namespace }}
spec:
  refreshInterval: {{ .Values.externalSecret.refreshInterval | default "1h" }}
  secretStoreRef:
    name: cloud-vault
    kind: SecretStore
  target:
    name: {{ include "todo-chat-bot.fullname" . }}-secrets
    creationPolicy: Owner
  data:
    - secretKey: DATABASE_URL
      remoteRef:
        key: todo-database-url
    - secretKey: JWT_SECRET
      remoteRef:
        key: todo-jwt-secret
    - secretKey: OPENAI_API_KEY
      remoteRef:
        key: todo-openai-api-key
    - secretKey: BETTER_AUTH_SECRET
      remoteRef:
        key: todo-better-auth-secret
{{- end }}
```

### Tier 3: Production (External Secrets + Sealed Secrets fallback)

```
Cloud Vault → ESO → K8s Secret → Pod env vars
                                     ↑
Sealed Secrets (backup) ─────────────┘  (for bootstrapping / offline)
```

| Property          | Value                                                    |
|-------------------|----------------------------------------------------------|
| **Storage**       | Cloud secret manager with separate production vault      |
| **Sync**          | ESO with `refreshInterval: 30m` (more frequent)         |
| **Encryption**    | Cloud KMS + K8s etcd encryption at rest enabled          |
| **Rotation**      | Automatic (ESO) + scheduled manual (DB creds quarterly)  |
| **Access control**| Cloud IAM + K8s RBAC + NetworkPolicy                     |
| **Audit**         | Cloud audit log on every secret read/write               |

**Production hardening**:
```yaml
# values-production.yaml
secrets:
  create: false           # Never create from Helm values
externalSecret:
  enabled: true
  secretStore: azure-keyvault-prod
  refreshInterval: 30m    # Tighter sync window
```

## Access Control Rules

### Principle of Least Privilege Matrix

| Principal                    | Secret access              | Method                        |
|------------------------------|----------------------------|-------------------------------|
| Backend pod (todo-backend)   | DATABASE_URL, JWT_SECRET, OPENAI_API_KEY | K8s Secret via `secretKeyRef` |
| Frontend pod (todo-frontend) | BETTER_AUTH_SECRET          | K8s Secret via `secretKeyRef` |
| CI/CD pipeline               | REGISTRY_PASSWORD, KUBE_CONFIG | GitHub Secrets               |
| ESO controller               | All vault secrets (read-only) | Cloud IAM role              |
| Developer (Minikube)         | All (local only)           | `values.yaml` plaintext       |
| SRE / Ops                    | Vault UI (audit-logged)    | Cloud IAM with MFA            |

### K8s RBAC for Secrets

```yaml
# Only allow backend service account to read its own secrets
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: secret-reader
  namespace: {{ .Release.Namespace }}
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames:
      - {{ include "todo-chat-bot.fullname" . }}-secrets
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: todo-backend-secret-reader
  namespace: {{ .Release.Namespace }}
subjects:
  - kind: ServiceAccount
    name: {{ include "todo-chat-bot.serviceAccountName" . }}
roleRef:
  kind: Role
  name: secret-reader
  apiGroup: rbac.authorization.k8s.io
```

### Network-Level Secret Protection

```yaml
# Deny all pods from accessing K8s API except those with service account
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-secret-exfil
  namespace: {{ .Release.Namespace }}
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress:
    # Allow DNS
    - to: []
      ports:
        - port: 53
          protocol: UDP
    # Allow Neon PostgreSQL
    - to:
        - ipBlock:
            cidr: 0.0.0.0/0
      ports:
        - port: 5432
          protocol: TCP
    # Allow HTTPS (OpenAI API, external services)
    - to:
        - ipBlock:
            cidr: 0.0.0.0/0
      ports:
        - port: 443
          protocol: TCP
    # Allow intra-namespace (Kafka, Dapr)
    - to:
        - podSelector: {}
```

## Rotation Policy

### Per-Secret Rotation Schedule

| Secret              | Classification | Rotation frequency | Method                       | Downtime |
|---------------------|---------------|--------------------|------------------------------ |----------|
| `DATABASE_URL`      | Critical       | 90 days            | Neon credential rotation → update vault → ESO syncs | Zero (dual-credential) |
| `JWT_SECRET`        | Critical       | 90 days            | Generate new key → update vault → ESO syncs → old tokens expire naturally | Zero (grace period) |
| `OPENAI_API_KEY`    | High           | 180 days           | Rotate in OpenAI dashboard → update vault → ESO syncs | Zero |
| `BETTER_AUTH_SECRET`| High           | 90 days            | Generate new key → update vault → ESO syncs | Zero (session re-auth) |
| `REGISTRY_PASSWORD` | Medium         | 365 days           | Rotate in registry → update GitHub Secrets | None (CI/CD only) |
| `KUBE_CONFIG`       | Critical       | 90 days            | Rotate cluster credentials → update GitHub Secrets | None (CI/CD only) |

### Rotation Procedure

```
1. Generate new secret value
2. Store new value in cloud vault (new version)
3. ESO detects change within refreshInterval
4. K8s Secret updated automatically
5. Pods pick up new secret on next restart (or via Reloader)
6. Verify application health
7. Revoke old secret value after grace period
```

**Automated restart on secret change** (using Stakater Reloader):
```yaml
# Add to deployment metadata annotations
annotations:
  reloader.stakater.com/auto: "true"
```

This triggers a rolling restart when the mounted K8s Secret changes, ensuring pods pick up rotated secrets without manual intervention.

### JWT Rotation Grace Period

```
Day 0:  New JWT_SECRET deployed
Day 0-7: Both old and new keys accepted (dual-key validation)
Day 7:  Old key removed, only new key accepted
```

Implementation: Store `JWT_SECRET` and `JWT_SECRET_PREVIOUS` in vault. Backend validates against both during the grace window.

## Environment Separation Plan

### Vault / Secret Manager Separation

| Environment | Vault instance               | Namespace   | IAM principal               |
|-------------|------------------------------|-------------|------------------------------|
| Minikube    | None (K8s Opaque Secret)     | default     | N/A                          |
| Staging     | `todo-staging-kv`            | staging     | `todo-staging-identity`      |
| Production  | `todo-production-kv`         | production  | `todo-production-identity`   |

**Rules**:
- Each environment has its own vault instance (never shared)
- Production vault has stricter IAM policies and audit logging
- Cross-environment secret access is denied at IAM level
- Staging secrets use test/sandbox API keys, never production keys

### Secret Values Per Environment

| Secret              | Minikube                     | Staging                        | Production                    |
|---------------------|------------------------------|--------------------------------|-------------------------------|
| `DATABASE_URL`      | Local or Neon dev branch     | Neon staging branch            | Neon production branch        |
| `JWT_SECRET`        | Any dev value                | Random 256-bit key             | Random 256-bit key (different)|
| `OPENAI_API_KEY`    | Test key (low quota)         | Dev/staging org key            | Production org key            |
| `BETTER_AUTH_SECRET`| Any dev value                | Random 256-bit key             | Random 256-bit key (different)|

### Namespace Isolation

```
Cluster
├── default          (Minikube dev)
├── staging          (staging deployment)
│   ├── K8s Secrets (created by ESO from staging vault)
│   └── NetworkPolicy (restrict cross-namespace)
├── production       (production deployment)
│   ├── K8s Secrets (created by ESO from production vault)
│   └── NetworkPolicy (strict deny-all + explicit allow)
├── kafka            (Strimzi operator + brokers)
├── dapr-system      (Dapr control plane)
└── monitoring       (Prometheus, Grafana, Loki)
```

Each namespace has:
- Own set of K8s Secrets (never shared across namespaces)
- Own ServiceAccount with scoped RBAC
- NetworkPolicy preventing cross-namespace secret access

## Secret Hygiene Rules

### Never Do

| Anti-pattern                           | Risk                                    |
|----------------------------------------|-----------------------------------------|
| Secrets in `values.yaml` (prod)        | Committed to git, visible in repo       |
| Secrets in Dockerfile / image layers   | Extractable from any image pull         |
| Secrets in CI/CD logs                  | Visible to anyone with repo access      |
| Secrets in ConfigMap                   | Not base64 encoded, no access control   |
| Shared secrets across environments     | Staging breach compromises production   |
| Long-lived secrets without rotation    | Increased exposure window               |

### Always Do

| Practice                               | Implementation                           |
|----------------------------------------|------------------------------------------|
| Encrypt secrets at rest               | Cloud KMS + etcd encryption               |
| Audit secret access                   | Cloud audit logs + K8s audit policy       |
| Scope secrets to services             | RBAC `resourceNames` on specific secrets  |
| Rotate on schedule                    | ESO `refreshInterval` + manual rotation   |
| Use separate vaults per environment   | Dedicated vault instances                 |
| Mark secrets as sensitive in CI/CD    | GitHub Secrets (automatically masked)     |

## Constraints Checklist

- [ ] No secrets stored in plaintext in any git-tracked file (production)
- [ ] No secrets baked into Docker images or layers
- [ ] No secrets printed in CI/CD logs or workflow outputs
- [ ] Principle of least privilege: each pod accesses only the secrets it needs
- [ ] Separate vault instances per environment (staging and production never share)
- [ ] K8s RBAC restricts secret access to named service accounts
- [ ] All production secrets encrypted at rest via cloud KMS
- [ ] Rotation schedule defined for every secret (max 180 days)
- [ ] External Secrets Operator syncs vault → K8s Secret automatically
- [ ] Cross-namespace secret access denied via NetworkPolicy
- [ ] Audit logging enabled on all vault read/write operations
- [ ] `secrets.create: false` in staging and production values files
