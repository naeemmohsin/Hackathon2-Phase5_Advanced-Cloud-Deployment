# Research: Production Deployment (Minikube to Cloud Kubernetes)

**Feature**: 009-production-deployment
**Date**: 2026-02-14

## R1: Container Registry Choice

**Decision**: GitHub Container Registry (GHCR)
**Rationale**: Already using GitHub for source code; GHCR integrates natively with
GitHub Actions (no extra credentials for `GITHUB_TOKEN`); free for public repos;
private repo access controlled via GitHub permissions.
**Alternatives considered**:
- Docker Hub: Rate limits (100 pulls/6h anonymous), requires separate credentials
- AWS ECR: Vendor lock-in, requires AWS IAM setup
- Azure ACR: Only relevant if choosing AKS exclusively

## R2: Cloud Provider Strategy

**Decision**: Provider-agnostic Helm chart with AKS as reference implementation
**Rationale**: The spec targets AKS/GKE/OKE. Rather than committing to one, we
create a provider-agnostic `values-production.yaml` that works on any managed
Kubernetes cluster. The CI/CD pipeline uses `kubeconfig` secrets, which work
identically across providers. AKS is used as the reference example in documentation
because it has the simplest CLI setup (`az aks get-credentials`).
**Alternatives considered**:
- Single provider (AKS only): Violates constitution principle V (no vendor lock-in)
- Multi-provider CI/CD: Over-engineering; one pipeline with `kubeconfig` is sufficient

## R3: Secret Management Approach

**Decision**: Kubernetes Secrets (native) with External Secrets Operator (ESO) ready
**Rationale**: Current values.yaml has secrets in plain text — must fix. For local
(Minikube), Kubernetes Secrets are sufficient. For cloud, we template the secret.yaml
to optionally reference ExternalSecret CRDs. This avoids committing secrets to git
while keeping the local workflow simple. ESO support is documented but not required.
**Alternatives considered**:
- Sealed Secrets: Requires additional operator install; overkill for this project
- HashiCorp Vault: Enterprise complexity not justified
- Dapr Secrets API: Good for runtime, but doesn't solve storage-at-rest

## R4: Ingress Controller

**Decision**: NGINX Ingress Controller with cert-manager for TLS
**Rationale**: NGINX ingress is the most widely supported Kubernetes ingress
controller, works on all cloud providers, and is the default for Minikube
(`minikube addons enable ingress`). cert-manager handles Let's Encrypt TLS
certificates automatically.
**Alternatives considered**:
- Cloud ALB (AWS ALB, Azure AGIC): Vendor-specific, violates portability
- Traefik: Good but less ecosystem support for Helm charts
- Istio Gateway: Overkill — we use Dapr, not Istio

## R5: CI/CD Pipeline Structure

**Decision**: Single GitHub Actions workflow with conditional stages
**Rationale**: One workflow file `.github/workflows/ci-cd.yml` with jobs for build,
test, scan, push, and deploy. Branch-based triggers: feature branches run
build+test only; main branch runs the full pipeline including deployment. This
matches FR-010 and FR-011 from the spec.
**Alternatives considered**:
- Multiple workflow files: More complex, harder to maintain order
- GitLab CI: Not using GitLab
- ArgoCD GitOps: Good pattern but adds infrastructure (ArgoCD operator)

## R6: Logging Framework

**Decision**: `python-json-logger` for all Python services
**Rationale**: Minimal dependency, integrates with Python's standard `logging`
module (which all services already use). Produces structured JSON to stdout that
any log aggregator (CloudWatch, Loki, ELK) can parse. Existing `extra={}` metadata
in event handlers will automatically appear as JSON fields.
**Alternatives considered**:
- structlog: More features but heavier dependency; overkill for simple services
- loguru: Non-standard; doesn't integrate with existing logging.getLogger() calls
- Custom formatter: Maintenance burden

## R7: Multi-Stage Build Strategy for Python Services

**Decision**: Two-stage build (builder + runtime) using python:3.11-slim-bookworm
**Rationale**: Stage 1 installs dependencies into a virtual env. Stage 2 copies
the virtual env and application code onto a clean slim image. This removes pip,
setuptools, and build artifacts from the final image. Target: under 200MB per
service. All services use the same pattern for consistency.
**Alternatives considered**:
- Alpine base: Smaller but requires musl workarounds for psycopg2
- Distroless: No shell for debugging; poor developer experience
- Single-stage with cleanup: Still leaves package manager metadata

## R8: Health Endpoint Strategy

**Decision**: Dedicated `/health` (liveness) and `/ready` (readiness) endpoints
**Rationale**: Backend currently uses `/docs` for probes — fragile and semantically
wrong. Each service gets `/health` (am I alive?) and `/ready` (can I serve
traffic?). Readiness checks database connectivity. Liveness is always lightweight.
Startup probes use `/health` with higher failure threshold.
**Alternatives considered**:
- Single /health endpoint: Can't distinguish liveness from readiness
- TCP probes: Don't validate application health
- gRPC health: Services use HTTP, not gRPC

## R9: Resource Limits Strategy

**Decision**: Conservative defaults with overrides in values-production.yaml
**Rationale**: Local (Minikube, 8GB RAM) needs small allocations. Production needs
higher limits. Resource requests ensure scheduling; limits prevent runaway usage.

| Service | CPU Request | CPU Limit | Memory Request | Memory Limit |
|---------|------------|-----------|----------------|--------------|
| backend | 100m | 500m | 128Mi | 512Mi |
| frontend | 100m | 300m | 128Mi | 256Mi |
| audit-consumer | 50m | 200m | 64Mi | 256Mi |
| notification-consumer | 50m | 200m | 64Mi | 256Mi |
| reminder-scheduler | 50m | 200m | 64Mi | 256Mi |

## R10: Network Security Model

**Decision**: Deny-all default + explicit allow rules per service
**Rationale**: Matches FR-016. Default NetworkPolicy denies all ingress. Explicit
policies allow: ingress→frontend, ingress→backend, backend→kafka, consumers→kafka,
all→neon-postgres (egress). This follows the principle of least privilege.
**Alternatives considered**:
- Allow-all (current): No security, violates constitution
- Service mesh (Istio): Overkill, already using Dapr for mTLS
- Calico policies: Provider-specific; standard NetworkPolicy is portable
