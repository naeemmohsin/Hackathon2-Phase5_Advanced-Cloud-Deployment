---
id: 002
title: Advanced Task Features Implementation Plan
stage: plan
date: 2026-02-14
surface: agent
model: claude-opus-4-6
feature: 008-advanced-task-features
branch: 008-advanced-task-features
user: ACER
command: /sp.plan
labels: ["plan", "priority", "tags", "search", "filter", "sort", "due-dates", "reminders", "recurring", "event-driven", "reminder-scheduler"]
links:
  spec: specs/008-advanced-task-features/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - specs/008-advanced-task-features/research.md
  - specs/008-advanced-task-features/data-model.md
  - specs/008-advanced-task-features/contracts/task-api.md
  - specs/008-advanced-task-features/contracts/tag-api.md
  - specs/008-advanced-task-features/contracts/event-schema-v1-extended.md
  - specs/008-advanced-task-features/contracts/reminder-scheduler.md
  - specs/008-advanced-task-features/quickstart.md
  - specs/008-advanced-task-features/plan.md
tests:
  - N/A
---

## Prompt

/sp.plan Spec-8: Advanced Task Features

Execute implementation planning for Spec-8 (Advanced Task Features) covering:
- Phase 0 Research: Decision records for priority storage, tag relationships,
  reminder scheduling, recurring task generation, event schema evolution,
  full-text search, filter/sort architecture, reminder cancellation
- Phase 1 Design: Data model, API contracts, event schema extension,
  reminder-scheduler service contract, quickstart guide, completed plan

Done When: Recurring works automatically, Reminders trigger via event,
Priority & tags fully functional, Search/filter/sort production-ready

## Response snapshot

Created 8 implementation plan artifacts for Spec-8 on branch
`008-advanced-task-features`:

**Phase 0 — Research (8 decisions)**:
- R1: String enum priority (low/medium/high) on Task table
- R2: Tag + TaskTag join table with owner_id scoping (many-to-many)
- R3: Polling reminder-scheduler service (30s interval, Dapr Jobs deferred)
- R4: Synchronous recurrence in toggle_task() service layer
- R5: Additive v1 event payload (no version bump, backward-compatible)
- R6: PostgreSQL ILIKE for full-text search on title + description
- R7: Dynamic query params on GET /tasks for filter/sort
- R8: reminder_fired boolean flag for reminder cancellation

**Phase 1 — Design (7 artifacts)**:
- data-model.md: Task (extended with 6 new columns), Tag, TaskTag, enums
- contracts/task-api.md: Extended CRUD + search/filter/sort query params
- contracts/tag-api.md: Tag CRUD (POST, GET, DELETE /tags)
- contracts/event-schema-v1-extended.md: Additive v1 payload + ReminderTriggered
- contracts/reminder-scheduler.md: Polling service contract
- quickstart.md: Developer testing guide with curl examples
- plan.md: Complete plan with 8 design decisions, constitution check (6/6 pass)

## Outcome

- Impact: Complete implementation plan with 8 research decisions and 7 design artifacts
- Tests: N/A (planning phase, no code)
- Files: 8 files created (research.md, data-model.md, 4 contracts, quickstart.md, plan.md)
- Next prompts: /sp.tasks for 008-advanced-task-features
- Reflection: Plan follows Spec-7 patterns (fire-and-forget events, Dapr Pub/Sub, consumer services). Key trade-off: synchronous recurrence in toggle_task() over event-driven consumer — chosen for immediate user visibility (SC-007 <2s). Reminder-scheduler is a new service type (polling vs subscription) but still uses Dapr Pub/Sub for output, maintaining infrastructure abstraction.

## Evaluation notes (flywheel)

- Failure modes observed: None
- Graders run and results (PASS/FAIL): Constitution check PASS (6/6 principles)
- Prompt variant (if applicable): N/A
- Next experiment (smallest change to try): N/A
