<!--
=== Sync Impact Report ===
Version change: 1.0.0 → 2.0.0 (MAJOR)
Bump rationale: Backward-incompatible governance change — architecture
  redefined from synchronous monolith to event-driven microservices;
  6 new principles replace Phase-3 principles; new sections added for
  Kafka, Dapr, deployment, scalability, and DevOps standards.

Modified principles:
  - "Spec-Driven Development" → "Spec-Driven Agentic Workflow" (expanded)
  - "Zero Manual Coding" → retained, unchanged
  - "Stateless Backend Design" → "Cloud-Native Kubernetes-First Design" (redefined)
  - "Tool-Only AI Actions" → "Event-Driven Loosely Coupled Services" (replaced)
  - "User Isolation and Security" → "Infrastructure Abstraction via Dapr" (replaced)
  - "Ordered Specification Execution" → "Production-Grade Deployment Standards" (replaced)

Added sections:
  + Architecture Constraints (event-driven, Kafka, Dapr, stateless)
  + Advanced Feature Requirements
  + Kafka Standards
  + Dapr Standards
  + Deployment Standards (Minikube + Cloud)
  + Security Requirements (expanded for K8s/Dapr)
  + DevOps Standards
  + Scalability Principles
  + Success Criteria
  + Development Workflow

Removed sections:
  - Phase-3 Architecture Constraints (replaced by broader cloud-native constraints)
  - Ordered Specification Execution (no longer relevant)

Templates status:
  ✅ plan-template.md — Constitution Check section is dynamic; no update needed
  ✅ spec-template.md — Requirements/scenarios structure is generic; compatible
  ✅ tasks-template.md — Phase-based structure accommodates new task categories
  ✅ phr-template.prompt.md — No constitution references; compatible

Follow-up TODOs: None — all placeholders resolved.
=== End Sync Impact Report ===
-->

# Todo Chatbot — Phase-5 Constitution

## Core Principles

### I. Spec-Driven Agentic Workflow

All implementation MUST follow the spec → plan → tasks → Claude Code pipeline.
No code is written without a preceding specification and plan. Agents execute
tasks autonomously; human intervention is reserved for architectural decisions
and acceptance validation. Every feature starts as a spec, is decomposed into
a plan, broken into testable tasks, and executed by Claude Code agents.

### II. Zero Manual Coding

All application code MUST be generated via Claude Code or agentic tools.
Manual coding is prohibited. This ensures traceability from spec to
implementation and enables full prompt-history recording of every change.
Developers interact with the system through specs, plans, and natural
language — never by editing source code directly.

### III. Cloud-Native Kubernetes-First Design

All services MUST be designed for Kubernetes deployment from inception.
Containers are the unit of deployment. Helm charts define all infrastructure.
Services MUST run identically on Minikube (local) and production clusters
(AKS/GKE/OKE). No service may depend on host-specific configuration or
local file paths. Environment differences are expressed solely through
Helm values files.

### IV. Event-Driven Loosely Coupled Services

All task operations MUST publish domain events to Kafka topics. Services
communicate exclusively via events — no synchronous cross-service blocking
is permitted. Producers and consumers MUST be independent services with
separate deployments, scaling, and failure domains. Direct service-to-service
HTTP calls are prohibited except through Dapr Service Invocation abstraction.

### V. Infrastructure Abstraction via Dapr

All infrastructure concerns (Pub/Sub, State, Secrets, Service Invocation)
MUST use Dapr sidecar abstractions. No service may import a direct Kafka
client library, hardcode service URLs, or embed credentials in code.
Infrastructure MUST be swappable via Dapr component configuration with
zero application code changes — ensuring no vendor lock-in.

### VI. Production-Grade Deployment Standards

Every service MUST include health checks (liveness, readiness, startup),
resource limits, graceful shutdown handling, and structured logging.
Docker images MUST be optimized and versioned with immutable tags.
CI/CD pipelines MUST build, test, scan, and deploy with zero manual
intervention. Rollback MUST be achievable within 60 seconds.

## Architecture Constraints

- All task operations publish domain events to Kafka
- Services communicate via Kafka topics (no tight coupling)
- Dapr sidecars handle Pub/Sub, State, Secrets, Service Invocation
- Infrastructure MUST be swappable via configuration (no vendor lock-in)
- Services MUST be stateless; persistence via Neon PostgreSQL or Dapr State Store
- Backend: FastAPI (Python 3.11) with Dapr sidecar
- Frontend: Next.js
- Database: Neon Serverless PostgreSQL
- AI: OpenAI Agents SDK (gpt-4o-mini) with MCP tools
- ORM: SQLModel
- Auth: Better Auth with JWT (preserved from Phase-2)
- Events: Apache Kafka (Strimzi) with Dapr Pub/Sub
- Deployment: Helm charts on Kubernetes

## Advanced Feature Requirements

- Recurring tasks MUST be asynchronous and event-driven
- Due dates and reminders MUST use scheduled triggers (Dapr Jobs API preferred)
- Priorities, tags, search, filter, and sort MUST be implemented at API level
- Audit log MUST consume the task-events topic
- Real-time sync MUST use event broadcasting via the task-updates topic
- All MCP tool mutations MUST produce corresponding domain events

## Kafka Standards

- **Topics**: task-events, reminders, task-updates (minimum required)
- Event schemas MUST be structured (CloudEvents v1.0) and versionable
- Producers and consumers MUST be independent services
- No synchronous cross-service blocking via Kafka
- Consumer groups MUST use `cg-` prefix naming convention
- Auto-commit MUST be disabled; consumers commit after processing
- Dead-letter queue (`todo.dlq`) MUST exist with 30-day retention
- Partition keys MUST ensure per-entity ordering (owner_id for tasks,
  conversation_id for chat)

## Dapr Standards

- Use Pub/Sub abstraction — no direct Kafka client required in application code
- Use State Store for portable persistence where applicable
- Use Service Invocation instead of hardcoded service URLs
- Use Secrets API or Kubernetes Secrets — no credentials in code
- Sidecar model enforced for all services
- mTLS MUST be enabled between sidecars in production
- Dapr component YAML MUST be templated via Helm values

## Deployment Standards

### Local (Minikube)

- Deploy Kafka via Strimzi or Redpanda operator
- Deploy Dapr with full component configuration
- Deploy all services via Helm charts
- Validate event flow end-to-end before cloud deployment
- Images built locally with `pullPolicy: Never`

### Cloud (AKS/GKE/OKE)

- Production Kubernetes cluster with namespaced environments
- Kafka via managed service (Confluent, Redpanda Cloud) or self-hosted Strimzi
- Dapr fully enabled: Pub/Sub, State, Jobs, Secrets
- CI/CD via GitHub Actions with branch-based environment promotion
- Monitoring via Prometheus + Grafana + Loki
- Secure secret management via External Secrets Operator or cloud KMS
- TLS enabled on all external endpoints
- Ingress controller (nginx or cloud ALB) for traffic routing

## Security Requirements

- JWT authentication preserved from Phase-2+; all API endpoints require valid JWT
- Secrets stored securely via Kubernetes Secrets or Dapr Secrets API
- No credentials in source code, Docker images, or Helm values (production)
- TLS MUST be enabled in cloud deployments
- Role-based access control where applicable
- User identity derived from verified JWT token
- MCP tools MUST enforce user_id ownership on all operations
- NetworkPolicy MUST restrict pod-to-pod traffic (deny-all default, explicit allow)
- Container images MUST run as non-root with read-only filesystem where possible
- Trivy security scan MUST gate CI/CD pipeline

## DevOps Standards

- Docker images MUST be optimized (multi-stage builds) and versioned with git SHA
- Helm charts MUST be production-ready with separate values per environment
- CI pipeline MUST build, test, scan, and deploy automatically
- Health checks (liveness, readiness, startup) MUST be configured for every service
- Kubernetes probes MUST use dedicated health endpoints, not application routes
- Release history limited to 5 (`--history-max 5`)
- Rollback via `helm rollback` achievable within 60 seconds

## Scalability Principles

- Horizontal scaling MUST be enabled for all services via HorizontalPodAutoscaler
- Kafka consumers MUST scale independently per consumer group
- No shared in-memory state between service instances
- Event handling MUST be idempotent (ProcessedEvent deduplication table)
- Pod Disruption Budgets MUST be configured for production deployments
- Resource requests and limits MUST be defined for every container

## Success Criteria

- Advanced features (recurring tasks, reminders, priorities, tags, search)
  are operational and accessible via MCP tools and AI assistant
- Kafka events are published by producers and consumed by all 4 consumer
  services (notification, audit, analytics, recurrence) correctly
- Dapr abstracts infrastructure successfully — services use only Dapr APIs,
  no direct Kafka or service-to-service HTTP calls
- Deployment works on both Minikube (local) and cloud Kubernetes (AKS/GKE/OKE)
- CI/CD pipeline deploys automatically from git push to production
- System demonstrates decoupled, scalable, event-driven architecture
  with independent service scaling and fault isolation

## Development Workflow

### Prohibited Actions

- No direct database access from AI agent code (MCP tools only)
- No hardcoded secrets, tokens, or connection strings
- No synchronous cross-service HTTP calls (use Dapr or events)
- No implementation without preceding spec and plan
- No manual code edits — all changes via Claude Code agents
- No deployment without passing CI/CD pipeline (lint, test, scan)

### Required Practices

- Every feature follows: spec → plan → tasks → implementation
- All architectural decisions documented via ADR when significant
- Prompt History Records (PHR) created for every user interaction
- All changes are small, testable, and reference specific code paths
- Commit after each task or logical group of tasks

## Governance

This constitution is the supreme governance document for the Todo Chatbot
Phase-5 project. It supersedes all other practices, conventions, and ad-hoc
decisions. All agents, specs, plans, and tasks MUST comply with these
principles.

### Amendment Procedure

1. Propose amendment with rationale and impact assessment
2. Document via `/sp.constitution` command
3. Version increment follows semantic versioning:
   - MAJOR: Principle removal, redefinition, or architectural change
   - MINOR: New principle or section added
   - PATCH: Clarification or wording fix
4. All dependent templates validated for consistency after amendment
5. Sync Impact Report generated and embedded in constitution file

### Compliance Review

- All PRs and code reviews MUST verify compliance with these principles
- Agents MUST check constitution before executing any plan or task
- Violations MUST be flagged and resolved before merge
- Constitution Check in plan-template.md MUST reference current principles

**Version**: 2.0.0 | **Ratified**: 2026-01-20 | **Last Amended**: 2026-02-14
