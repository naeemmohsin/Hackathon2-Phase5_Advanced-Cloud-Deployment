---
id: 003
title: Event-Driven Task Architecture Tasks
stage: tasks
date: 2026-02-14
surface: agent
model: claude-opus-4-6
feature: 007-event-driven-tasks
branch: 007-event-driven-tasks
user: ACER
command: /sp.tasks
labels: ["tasks", "event-driven", "kafka", "dapr", "pub-sub", "audit-consumer", "notification-consumer", "helm", "strimzi"]
links:
  spec: specs/007-event-driven-tasks/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - specs/007-event-driven-tasks/tasks.md
tests:
  - N/A
---

## Prompt

/sp.tasks

Execute task generation for Spec-7: Event-Driven Task Architecture. Load all design
documents (plan.md, spec.md, data-model.md, contracts/, research.md, quickstart.md),
extract user stories with priorities, map entities and contracts to stories, and
generate a phased task list organized by user story.

## Response snapshot

Generated `specs/007-event-driven-tasks/tasks.md` with 40 tasks across 7 phases:

- **Phase 1 (Setup)**: 5 tasks — create service directories, requirements.txt, Dapr config
- **Phase 2 (Foundational)**: 3 tasks — TaskEvent schemas, event publisher, ProcessedEvent model
- **Phase 3 (US1 - Event Publishing, P1 MVP)**: 5 tasks — modify create/update/toggle/delete_task() to publish events
- **Phase 4 (US2 - Audit Consumer, P2)**: 7 tasks — AuditRecord model, database, config, handler, FastAPI app, Dockerfile, logging
- **Phase 5 (US3 - Notification Consumer, P3)**: 6 tasks — ProcessedEvent model, database, config, handler, FastAPI app, Dockerfile
- **Phase 6 (US4 - Deployment, P4)**: 9 tasks — 7 Helm templates (Dapr pubsub, resiliency, Kafka topic, consumer deployments/services), values.yaml update, backend Dapr annotations
- **Phase 7 (Polish)**: 5 tasks — malformed event handling, Dockerfile update, Helm validation, end-to-end quickstart validation

Parallel opportunities: US1/US2/US3 can execute in parallel after Phase 2; Helm templates T030-T033 are parallelizable.
Suggested MVP: Phase 1 + Phase 2 + US1 (13 tasks).

## Outcome

- Impact: Complete task list with 40 executable tasks across 7 phases, organized by user story
- Tests: N/A (no tests explicitly requested in spec)
- Files: 1 file created (tasks.md)
- Next prompts: Execute tasks starting with Phase 1 Setup, or run individual tasks via Claude Code agents
- Reflection: Tasks derived from all 6 design documents. Each task includes exact file paths and specific implementation details sufficient for autonomous LLM execution. ProcessedEvent model intentionally duplicated in both consumer services to avoid shared-code coupling.

## Evaluation notes (flywheel)

- Failure modes observed: None
- Graders run and results (PASS/FAIL): Format validation PASS (all 40 tasks have checkbox + ID + story label where required + file paths)
- Prompt variant (if applicable): N/A
- Next experiment (smallest change to try): N/A
