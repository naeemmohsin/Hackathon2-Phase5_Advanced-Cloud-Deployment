---
id: 002
title: Production Deployment Plan
stage: plan
date: 2026-02-14
surface: agent
model: claude-opus-4-6
feature: 009-production-deployment
branch: 009-production-deployment
user: ACER
command: /sp.plan
labels: ["plan", "production", "deployment", "minikube", "cloud", "kubernetes", "ci-cd", "helm", "docker", "observability", "security"]
links:
  spec: specs/009-production-deployment/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - specs/009-production-deployment/research.md
  - specs/009-production-deployment/data-model.md
  - specs/009-production-deployment/quickstart.md
  - specs/009-production-deployment/contracts/ci-cd-pipeline.md
  - specs/009-production-deployment/contracts/helm-values.md
  - specs/009-production-deployment/contracts/kubernetes-resources.md
  - specs/009-production-deployment/contracts/dockerfile-standards.md
  - specs/009-production-deployment/contracts/observability.md
  - specs/009-production-deployment/plan.md
tests:
  - N/A
---

## Prompt

/sp.plan

Spec-9: Production Deployment (Minikube → Cloud Kubernetes)

Objective:
Deploy the full event-driven system locally and to cloud Kubernetes with CI/CD and production standards.

Phases:
1. Containerization - Optimize Dockerfiles (multi-stage), version images, push to registry
2. Local Deployment (Minikube) - Kafka, Dapr, Helm, verify events
3. Helm & Config Management - Production-ready charts, separate values
4. Cloud Deployment (AKS/GKE/OKE) - Provision cluster, ingress + TLS, HPA
5. CI/CD Pipeline - GitHub Actions (build, test, push, deploy)
6. Observability & Security - Probes, logging, JWT, RBAC

## Response snapshot

Completed /sp.plan for Spec-9 with 4 parallel research agents and 10 design decisions:

**Phase 0: Research (10 decisions)**
- R1: GHCR as container registry (native GitHub Actions integration)
- R2: Provider-agnostic Helm with AKS as reference implementation
- R3: K8s Secrets native with External Secrets Operator ready
- R4: NGINX Ingress Controller + cert-manager for TLS
- R5: Single GitHub Actions workflow with conditional stages
- R6: python-json-logger for structured JSON logging
- R7: Two-stage Docker builds (builder + runtime) for Python services
- R8: Dedicated /health (liveness) and /ready (readiness) endpoints
- R9: Conservative resource limits with production overrides
- R10: Deny-all NetworkPolicy default with explicit allow rules

**Phase 1: Design Artifacts (9 files)**
- data-model.md: 6 infrastructure entities (Helm values, CI/CD, HPA, Ingress, NetworkPolicy, Docker images)
- contracts/ci-cd-pipeline.md: GitHub Actions workflow with 4 jobs + environment separation
- contracts/helm-values.md: values.yaml extensions + values-production.yaml schema
- contracts/kubernetes-resources.md: Ingress, HPA, NetworkPolicy Go templates
- contracts/dockerfile-standards.md: Multi-stage build template for Python services
- contracts/observability.md: JSON logging, health probes, graceful shutdown patterns
- quickstart.md: Local and cloud deployment guide with troubleshooting

**Plan Summary**: 10 design decisions, Constitution Check 6/6 PASS, ~30 files to create/modify across Dockerfiles, Helm templates, CI/CD, and service code.

## Outcome

- Impact: Complete architecture plan for production deployment lifecycle
- Tests: N/A (plan phase)
- Files: 9 files created (research.md, data-model.md, quickstart.md, 5 contracts, plan.md)
- Next prompts: /sp.tasks for 009-production-deployment
- Reflection: Used 4 parallel research agents to explore Dockerfiles, Helm templates, CI/CD configs, and health endpoints simultaneously. The comprehensive gap analysis revealed 9 critical blocking issues for production. Design decisions are conservative and portable — no vendor lock-in, standard Kubernetes resources, GHCR for registry.

## Evaluation notes (flywheel)

- Failure modes observed: Agent output files returned empty on first read (used resume to retrieve)
- Graders run and results (PASS/FAIL): Constitution Check 6/6 PASS
- Prompt variant (if applicable): N/A
- Next experiment (smallest change to try): N/A
