---
id: 003
title: Phase-5 Cloud Event-Driven Constitution
stage: constitution
date: 2026-02-14
surface: agent
model: claude-opus-4-6
feature: none
branch: main
user: ACER
command: /sp.constitution
labels: ["constitution", "phase-5", "event-driven", "kafka", "dapr", "kubernetes", "cloud-deployment"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .specify/memory/constitution.md
tests:
  - N/A
---

## Prompt

/sp.constitution

Project: Todo Chatbot — Phase-5 (Advanced Cloud Deployment & Event-Driven Architecture)

Scope:
- Continuation of Phase-1 → Phase-4
- Covers advanced features, Kafka event-driven architecture, Dapr integration,
  Minikube deployment, and production deployment to AKS/GKE/OKE

Core principles:
- Spec-driven, agentic workflow (spec → plan → tasks → Claude Code)
- Zero manual coding
- Cloud-native, Kubernetes-first design
- Event-driven, loosely coupled microservices
- Infrastructure abstraction via Dapr
- Production-grade deployment standards

Architecture principles:
- All task operations publish domain events
- Services communicate via Kafka (no tight service coupling)
- Dapr sidecars handle Pub/Sub, State, Secrets, Service Invocation
- Infrastructure must be swappable via configuration (no vendor lock-in)
- Stateless services; persistence via Neon DB or Dapr State Store

Advanced feature requirements:
- Recurring tasks must be asynchronous (event-driven)
- Due dates & reminders must use scheduled triggers (Dapr Jobs API preferred)
- Priorities, tags, search, filter, sort implemented at API level
- Audit log must consume task-events topic
- Real-time sync must use event broadcasting (task-updates topic)

Kafka standards:
- Topics: task-events, reminders, task-updates
- Event schema must be structured and versionable
- Producers and consumers must be independent services
- No synchronous cross-service blocking

Dapr standards:
- Use Pub/Sub abstraction (no direct Kafka client required)
- Use State Store for portable persistence where applicable
- Use Service Invocation instead of hardcoded service URLs
- Use Secrets API or Kubernetes Secrets (no credentials in code)
- Sidecar model enforced for all services

Deployment standards:

Local (Minikube):
- Deploy Kafka (Strimzi or Redpanda)
- Deploy Dapr with full components
- Deploy via Helm charts
- Validate event flow end-to-end

Cloud (AKS/GKE/OKE):
- Production Kubernetes cluster
- Kafka (Redpanda Cloud, Confluent, or self-hosted)
- Dapr fully enabled (Pub/Sub, State, Jobs, Secrets)
- CI/CD via GitHub Actions
- Monitoring and logging configured
- Secure secret management

Security requirements:
- JWT authentication preserved from Phase-2+
- Secrets stored securely (K8s or Dapr Secrets)
- No credentials in source code
- TLS enabled in cloud deployments
- Role-based access where applicable

DevOps standards:
- Docker images optimized and versioned
- Helm charts production-ready
- Separate values for local vs cloud
- CI pipeline builds, tests, pushes, deploys
- Health checks and readiness probes required

Scalability principles:
- Horizontal scaling enabled for services
- Kafka consumers scale independently
- No shared in-memory state
- Idempotent event handling

Success criteria:
- Advanced features (recurring, reminders, priorities, tags, search) operational
- Kafka events published and consumed correctly
- Dapr abstracts infrastructure successfully
- Deployment works on Minikube and Cloud Kubernetes
- CI/CD pipeline deploys automatically
- System demonstrates decoupled, scalable architecture

## Response snapshot

Updated the project constitution at `.specify/memory/constitution.md` from version 1.0.0 to 2.0.0 (MAJOR bump) for Phase-5.

The constitution establishes 6 core principles for Advanced Cloud Deployment & Event-Driven Architecture:

1. **Spec-Driven Agentic Workflow** — spec → plan → tasks → Claude Code pipeline mandatory
2. **Zero Manual Coding** — all code generated via Claude Code agents
3. **Cloud-Native Kubernetes-First Design** — Helm charts, identical Minikube/cloud behavior
4. **Event-Driven Loosely Coupled Services** — Kafka events, no synchronous cross-service calls
5. **Infrastructure Abstraction via Dapr** — sidecar model, no vendor lock-in
6. **Production-Grade Deployment Standards** — health checks, CI/CD, 60s rollback

Added 10 sections: Architecture Constraints, Advanced Feature Requirements, Kafka Standards, Dapr Standards, Deployment Standards (Minikube + Cloud), Security Requirements, DevOps Standards, Scalability Principles, Success Criteria, and Development Workflow.

Sync Impact Report embedded as HTML comment. All 4 templates validated for compatibility.

## Outcome

- ✅ Impact: Established Phase-5 governance for event-driven cloud architecture
- 🧪 Tests: N/A (constitution document, no tests)
- 📁 Files: 1 file updated (.specify/memory/constitution.md)
- 🔁 Next prompts: /sp.specify for Phase-5 features (event schema, Kafka topics, Dapr components)
- 🧠 Reflection: MAJOR version bump justified — architecture fundamentally changed from synchronous monolith to event-driven microservices with Kafka/Dapr/K8s

## Evaluation notes (flywheel)

- Failure modes observed: None
- Graders run and results (PASS/FAIL): Manual review - PASS (all placeholders filled, version/dates correct, no bracket tokens, Sync Impact Report included)
- Prompt variant (if applicable): N/A
- Next experiment (smallest change to try): N/A
