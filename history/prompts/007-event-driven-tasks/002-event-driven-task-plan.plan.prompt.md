---
id: 002
title: Event-Driven Task Architecture Plan
stage: plan
date: 2026-02-14
surface: agent
model: claude-opus-4-6
feature: 007-event-driven-tasks
branch: 007-event-driven-tasks
user: ACER
command: /sp.plan
labels: ["plan", "event-driven", "kafka", "dapr", "pub-sub", "audit-log", "idempotency", "strimzi", "consumers"]
links:
  spec: specs/007-event-driven-tasks/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - specs/007-event-driven-tasks/plan.md
  - specs/007-event-driven-tasks/research.md
  - specs/007-event-driven-tasks/data-model.md
  - specs/007-event-driven-tasks/quickstart.md
  - specs/007-event-driven-tasks/contracts/event-schema.md
  - specs/007-event-driven-tasks/contracts/consumer-api.md
  - specs/007-event-driven-tasks/contracts/dapr-components.md
tests:
  - N/A
---

## Prompt

/sp.plan for Spec-7: Event-Driven Task Architecture (Kafka + Dapr Pub/Sub)

Execute the implementation planning workflow for the event-driven task architecture
feature. Generate research decisions, data model, API contracts, quickstart guide,
and the main implementation plan document.

## Response snapshot

Created implementation plan for Spec-7: Event-Driven Task Architecture at
`specs/007-event-driven-tasks/plan.md` on branch `007-event-driven-tasks`.

**Phase 0 — Research** (6 decisions):
- R1: Dapr Pub/Sub over direct Kafka client (sidecar abstraction)
- R2: Simplified CloudEvents-inspired JSON schema (forward-compatible)
- R3: Post-commit fire-and-forget publishing (outbox deferred to v1.1)
- R4: DB-backed idempotency via (event_id, consumer_name) unique constraint
- R5: Strimzi Kafka operator for Minikube (single-node ephemeral)
- R6: FastAPI consumer services with Dapr subscription endpoints

**Phase 1 — Design** (3 entities, 3 contracts):
- TaskEvent: JSON event payload (4 types, v1 schema)
- AuditRecord: Immutable audit log table (append-only)
- ProcessedEvent: Dedup tracking table (per-consumer idempotency)
- Event schema contract: Full field definitions, payload per event type, evolution rules
- Consumer API contract: Dapr subscription, event delivery, response codes
- Dapr components contract: Pub/Sub, Strimzi CRDs, resiliency policies

**Project structure**: Backend extended with event_publisher.py and event schemas;
2 new consumer services under services/; Helm chart extended with 7 new templates.

**Constitution check**: All 6 principles pass. No violations.

## Outcome

- ✅ Impact: Complete implementation plan with research, data model, contracts, and quickstart
- 🧪 Tests: N/A (planning artifacts, no code)
- 📁 Files: 7 files created (plan.md, research.md, data-model.md, quickstart.md, 3 contracts)
- 🔁 Next prompts: /sp.tasks for 007-event-driven-tasks
- 🧠 Reflection: Plan grounded in actual codebase — task.py service layer (create_task, update_task, delete_task, toggle_task), config.py settings, and existing Helm chart structure. Dapr HTTP API approach keeps application code simple with no Kafka client dependency.

## Evaluation notes (flywheel)

- Failure modes observed: None
- Graders run and results (PASS/FAIL): Constitution check — PASS (6/6 principles)
- Prompt variant (if applicable): N/A
- Next experiment (smallest change to try): N/A
