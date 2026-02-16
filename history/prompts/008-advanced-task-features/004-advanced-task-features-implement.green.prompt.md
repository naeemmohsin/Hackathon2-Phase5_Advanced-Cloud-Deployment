---
id: 004
title: Advanced Task Features Implementation
stage: green
date: 2026-02-14
surface: agent
model: claude-opus-4-6
feature: 008-advanced-task-features
branch: 008-advanced-task-features
user: ACER
command: /sp.implement
labels: ["implement", "priority", "tags", "search", "filter", "sort", "due-dates", "reminders", "recurring", "reminder-scheduler", "helm"]
links:
  spec: specs/008-advanced-task-features/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - backend/app/models/tag.py
  - backend/app/models/task.py
  - backend/app/models/__init__.py
  - backend/app/schemas/tag.py
  - backend/app/schemas/task.py
  - backend/app/schemas/events.py
  - backend/app/services/tag.py
  - backend/app/services/task.py
  - backend/app/api/tags.py
  - backend/app/api/tasks.py
  - backend/app/main.py
  - services/reminder-scheduler/app/__init__.py
  - services/reminder-scheduler/app/config.py
  - services/reminder-scheduler/app/schemas.py
  - services/reminder-scheduler/app/database.py
  - services/reminder-scheduler/app/scheduler.py
  - services/reminder-scheduler/app/main.py
  - services/reminder-scheduler/Dockerfile
  - services/reminder-scheduler/requirements.txt
  - services/reminder-scheduler/.dockerignore
  - todo-chat-bot/templates/reminder-scheduler-deployment.yaml
  - todo-chat-bot/templates/reminder-scheduler-service.yaml
  - todo-chat-bot/templates/kafka-topic.yaml
  - todo-chat-bot/values.yaml
  - specs/008-advanced-task-features/tasks.md
tests:
  - N/A
---

## Prompt

/sp.implement

Execute all 40 tasks from specs/008-advanced-task-features/tasks.md across 7 phases
to implement advanced task features: priority, tags, search/filter/sort, due dates,
reminders, and recurring tasks.

## Response snapshot

Implemented all 40 tasks across 7 phases for Spec-8 Advanced Task Features:

**Phase 1: Setup (3 tasks)**
- T001: Created Tag + TaskTag models in backend/app/models/tag.py
- T002: Created tag Pydantic schemas in backend/app/schemas/tag.py
- T003: Added TaskPriority/RecurrenceRule enums + 6 new columns to Task model

**Phase 2: Foundational (5 tasks)**
- T004: Extended TaskEventPayload with 6 optional fields (priority, description, due_date, reminder_time, recurrence_rule, tags)
- T005-T006: Extended CreateTaskRequest/UpdateTaskRequest with new fields + validators
- T007: Extended TaskResponse with is_overdue computed field + tags list
- T008: Registered Tag/TaskTag imports in models/__init__.py

**Phase 3: US1 Priority+Tags (9 tasks)**
- T009-T010: Created tag CRUD service and API router (POST/GET/DELETE /tags)
- T011: Registered tags router in main.py
- T012-T013: Extended create_task()/update_task() with priority, tags, validation
- T014-T017: Updated all API endpoints with full TaskResponse construction

**Phase 4: US2 Search/Filter/Sort (2 tasks)**
- T018: Dynamic query builder in list_tasks() — ILIKE search, priority/tag/status/due_date filters, priority numeric mapping for sort, null handling for due_date sort
- T019: Added 8 query parameters to GET /tasks endpoint

**Phase 5: US3 Due Dates+Reminders (9 tasks)**
- T020-T026: Created reminder-scheduler service (config, schemas, database, polling logic, FastAPI app, Dockerfile, requirements)
- T027-T028: Added reminder cancellation (reminder_fired=True) on delete and toggle

**Phase 6: US4 Recurring Tasks (3 tasks)**
- T029: Implemented compute_next_due_date() with daily/weekly/monthly + month-end clamping
- T030: Extended toggle_task() with recurrence logic — generates next occurrence, copies tags, publishes TaskCreated event
- T031: Verified delete does not trigger recurrence (by design)

**Phase 7: Polish (9 tasks)**
- T032-T033: Created Helm Deployment + Service templates for reminder-scheduler
- T034: Extended values.yaml with reminderScheduler section
- T035-T037: Validated edge cases (tag_ids, empty search, reminder_time <= due_date)
- T038: Verified is_overdue computed property in all endpoints
- T039: Created reminder-scheduler database module
- T040: Added reminders Kafka topic to Strimzi CRD

**Files**: 25 files created/modified (11 backend, 9 reminder-scheduler, 4 Helm, 1 tasks.md)

## Outcome

- Impact: Full implementation of 5 feature areas (priority, tags, search/filter/sort, due dates+reminders, recurring tasks) with 1 new service and extended event payloads
- Tests: N/A (implementation phase)
- Files: 25 files created/modified across backend, services, and Helm
- Next prompts: /sp.git.commit_pr for 008-advanced-task-features
- Reflection: Implementation consolidated well — the task service rewrite (T012-T013 + T018 + T027-T030) covered most business logic in a single coherent file. The update_task() sentinel pattern (using ... for unset vs None for clear) handles nullable field updates cleanly. Reminder-scheduler uses raw SQL to avoid importing backend models directly, keeping services decoupled.

## Evaluation notes (flywheel)

- Failure modes observed: None
- Graders run and results (PASS/FAIL): All 40/40 tasks completed
- Prompt variant (if applicable): N/A
- Next experiment (smallest change to try): N/A
