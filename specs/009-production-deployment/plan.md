# Implementation Plan: Production Deployment (Minikube to Cloud Kubernetes)

**Branch**: `009-production-deployment` | **Date**: 2026-02-14 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `specs/009-production-deployment/spec.md`

## Summary

Deploy the full event-driven Todo Chatbot system (5 services, Kafka, Dapr) to local
Minikube and cloud Kubernetes (AKS/GKE/OKE) with production-grade standards. This
requires: optimizing all Dockerfiles (multi-stage, non-root), extending Helm charts
with ingress, HPA, NetworkPolicy, and RBAC, creating a CI/CD pipeline via GitHub
Actions, adding structured JSON logging and health probes to all services, creating
separate values files for local and production, and hardening secrets management.

## Technical Context

**Language/Version**: Python 3.11 (backend + 3 consumers), Node.js 18 (frontend)
**Primary Dependencies**: FastAPI, Uvicorn, SQLModel, Helm 3, Strimzi, Dapr, GitHub Actions
**Storage**: Neon PostgreSQL (external, no in-cluster DB)
**Testing**: Backend lint + pytest (future), frontend lint (`npm run lint`)
**Target Platform**: Kubernetes (Minikube local, AKS/GKE/OKE cloud)
**Project Type**: Web application (microservices)
**Performance Goals**: All pods Running within 120s (local) / 10min (cloud); HPA scales at 70% CPU
**Constraints**: Docker images <200MB (Python) / <300MB (frontend); rollback <60s; no credentials in source
**Scale/Scope**: 5 services, 5 Dockerfiles, ~15 Helm templates to create/modify, 1 CI/CD workflow

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle | Status | Evidence |
|---|-----------|--------|----------|
| I | Spec-Driven Agentic Workflow | PASS | Following spec → plan → tasks pipeline |
| II | Zero Manual Coding | PASS | All changes via Claude Code agents |
| III | Cloud-Native Kubernetes-First | PASS | Entire spec is about K8s deployment |
| IV | Event-Driven Loosely Coupled Services | PASS | Preserving existing Kafka/Dapr architecture |
| V | Infrastructure Abstraction via Dapr | PASS | Dapr components maintained; no direct Kafka clients |
| VI | Production-Grade Deployment Standards | PASS | This spec IS about achieving these standards |

**Post-Phase 1 re-check**: All 6 principles still pass. Design decisions (R1-R10 in
research.md) maintain vendor neutrality (GHCR is swappable), Dapr abstraction, and
production standards (multi-stage builds, structured logging, health probes, HPA,
NetworkPolicy).

## Design Decisions

### DD1: Multi-Stage Dockerfiles for All Python Services

**Problem**: 4 of 5 Python services use single-stage builds (~400MB images).
**Decision**: Convert to 2-stage builds (builder installs deps → runtime copies venv).
**Rationale**: Reduces image size to <200MB, removes build tools from production
images, aligns with FR-006.
**Reference**: [contracts/dockerfile-standards.md](contracts/dockerfile-standards.md)

### DD2: Separate values-production.yaml

**Problem**: Single values.yaml has Minikube-only settings (`pullPolicy: Never`,
`NodePort`, no resource limits, secrets in plain text).
**Decision**: Create `values-production.yaml` that overrides: image registry+pullPolicy,
service type (ClusterIP behind ingress), resource limits, replica counts, ingress
config, autoscaling, NetworkPolicy, and secret creation flag.
**Rationale**: Environment separation via Helm values layering (FR-007). Local
workflow unchanged; production adds `-f values-production.yaml`.
**Reference**: [contracts/helm-values.md](contracts/helm-values.md)

### DD3: GHCR as Container Registry

**Problem**: No container registry configured; images are local-only.
**Decision**: Use GitHub Container Registry (GHCR) with git SHA tags.
**Rationale**: Native GitHub Actions integration, no extra credentials, git SHA
provides immutable versioning (FR-006, SC-004).
**Reference**: [research.md](research.md) R1

### DD4: Single CI/CD Workflow with Branch-Based Stages

**Problem**: No CI/CD automation exists.
**Decision**: One `.github/workflows/ci-cd.yml` with 4 jobs: build-and-test →
security-scan → push-images → deploy. Feature branches run build+test only;
main runs the full pipeline.
**Rationale**: Matches FR-010, FR-011. Single file is simpler to maintain than
multiple workflows.
**Reference**: [contracts/ci-cd-pipeline.md](contracts/ci-cd-pipeline.md)

### DD5: Structured JSON Logging via python-json-logger

**Problem**: Services use plain text logging; log aggregators can't parse structured
fields.
**Decision**: Add `python-json-logger` to all Python services. Create shared
`setup_logging()` function pattern. Existing `extra={}` metadata automatically
becomes JSON fields.
**Rationale**: FR-013 requires structured JSON logs. Minimal code change — just
configure the formatter.
**Reference**: [contracts/observability.md](contracts/observability.md)

### DD6: Dedicated /health and /ready Endpoints

**Problem**: Backend uses `/docs` for liveness probes (fragile); no readiness probes
with dependency checks; no startup probes.
**Decision**: All services get `/health` (liveness, lightweight) and `/ready`
(readiness, checks DB connectivity). Startup probes use `/health` with high
failure threshold. Deployment templates updated with all 3 probe types.
**Rationale**: FR-014 requires liveness, readiness, and startup probes.
**Reference**: [contracts/observability.md](contracts/observability.md)

### DD7: NGINX Ingress + cert-manager for TLS

**Problem**: No ingress resource exists; services exposed via NodePort.
**Decision**: Create `ingress.yaml` template, conditional on `ingress.enabled`.
Uses NGINX ingress class with cert-manager annotations for automatic TLS.
**Rationale**: FR-008. NGINX is the most portable ingress controller across
cloud providers. cert-manager automates Let's Encrypt certificates.
**Reference**: [contracts/kubernetes-resources.md](contracts/kubernetes-resources.md)

### DD8: HPA for Backend Autoscaling

**Problem**: Fixed replica counts; no autoscaling under load.
**Decision**: Create `hpa.yaml` template for backend Deployment. CPU-based
scaling at 70% threshold, min 2, max 10 replicas. Conditional on
`autoscaling.backend.enabled`.
**Rationale**: FR-009. Backend is the most CPU-intensive service (handles all
API requests). Consumers scale via Kafka consumer groups (future spec).
**Reference**: [contracts/kubernetes-resources.md](contracts/kubernetes-resources.md)

### DD9: NetworkPolicy with Deny-All Default

**Problem**: No network segmentation; all pods can communicate freely.
**Decision**: Create `network-policy.yaml` with default deny-all ingress +
explicit allow rules per service. Backend accepts from ingress controller;
consumers accept from Dapr sidecar only.
**Rationale**: FR-016. Defense-in-depth; prevents lateral movement in case
of compromise.
**Reference**: [contracts/kubernetes-resources.md](contracts/kubernetes-resources.md)

### DD10: Conditional Secret Creation

**Problem**: Secrets hardcoded in values.yaml; committed to git.
**Decision**: Add `secrets.createFromValues` flag. Local: true (create from
values for convenience). Production: false (secrets pre-created in cluster
manually or via External Secrets Operator).
**Rationale**: FR-005. Secrets MUST NOT be in values files in production.
Local convenience preserved.
**Reference**: [contracts/helm-values.md](contracts/helm-values.md)

## Project Structure

### Documentation (this feature)

```text
specs/009-production-deployment/
├── plan.md              # This file
├── research.md          # Phase 0: 10 research decisions
├── data-model.md        # Phase 1: 6 infrastructure entities
├── quickstart.md        # Phase 1: Local and cloud deployment guide
├── contracts/
│   ├── ci-cd-pipeline.md        # GitHub Actions workflow contract
│   ├── helm-values.md           # Values schema for local + production
│   ├── kubernetes-resources.md  # Ingress, HPA, NetworkPolicy templates
│   ├── dockerfile-standards.md  # Multi-stage build standards
│   └── observability.md         # Logging, probes, graceful shutdown
└── tasks.md             # Phase 2 output (/sp.tasks command)
```

### Source Code (repository root)

```text
# Files to CREATE (new)
.github/
└── workflows/
    └── ci-cd.yml                    # CI/CD pipeline

todo-chat-bot/
├── values-production.yaml           # Production Helm overrides
└── templates/
    ├── ingress.yaml                 # Ingress resource
    ├── hpa.yaml                     # HorizontalPodAutoscaler
    └── network-policy.yaml          # NetworkPolicy resources

# Files to MODIFY (existing)
backend/
├── Dockerfile                       # Convert to multi-stage
├── requirements.txt                 # Add python-json-logger
└── app/
    ├── main.py                      # Add /ready, setup_logging, graceful shutdown
    └── logging_config.py            # NEW: shared logging setup

services/audit-consumer/
├── Dockerfile                       # Convert to multi-stage
├── requirements.txt                 # Add python-json-logger
└── app/main.py                      # Add /ready, setup_logging, graceful shutdown

services/notification-consumer/
├── Dockerfile                       # Convert to multi-stage
├── requirements.txt                 # Add python-json-logger
└── app/main.py                      # Add /ready, setup_logging, graceful shutdown

services/reminder-scheduler/
├── Dockerfile                       # Convert to multi-stage + non-root
├── requirements.txt                 # Add python-json-logger
└── app/main.py                      # Add /ready, setup_logging

todo-chat-bot/
├── values.yaml                      # Add resource limits, ingress/HPA/NP defaults
└── templates/
    ├── secret.yaml                  # Wrap with createFromValues conditional
    ├── backend-deployment.yaml      # Update probes to /health, /ready; add startup probe
    ├── frontend-deployment.yaml     # Update probes; add startup probe
    ├── audit-consumer-deployment.yaml        # Update probes; add startup probe
    ├── notification-consumer-deployment.yaml  # Update probes; add startup probe
    └── reminder-scheduler-deployment.yaml    # Update probes; add startup probe
```

**Structure Decision**: Existing multi-service web application structure preserved.
New files are infrastructure (CI/CD, Helm templates) and observability additions
(logging config). No new application services created.

## Complexity Tracking

> No constitution violations detected. All design decisions align with principles.

| Decision | Complexity | Justification |
|----------|-----------|---------------|
| 10 new/modified Helm templates | Moderate | Required for production readiness (FR-007 through FR-016) |
| CI/CD pipeline | Moderate | Single workflow, 4 jobs, standard GitHub Actions patterns |
| 4 Dockerfile rewrites | Low | Same pattern applied 4 times |
| Structured logging | Low | Add dependency + configure formatter |
