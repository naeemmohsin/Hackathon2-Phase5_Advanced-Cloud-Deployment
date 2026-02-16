---
id: 003
title: Advanced Task Features Task Generation
stage: tasks
date: 2026-02-14
surface: agent
model: claude-opus-4-6
feature: 008-advanced-task-features
branch: 008-advanced-task-features
user: ACER
command: /sp.tasks
labels: ["tasks", "priority", "tags", "search", "filter", "sort", "due-dates", "reminders", "recurring", "reminder-scheduler"]
links:
  spec: specs/008-advanced-task-features/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - specs/008-advanced-task-features/tasks.md
tests:
  - N/A
---

## Prompt

/sp.tasks

Generate actionable, dependency-ordered tasks for Spec-8 (Advanced Task Features)
based on plan.md, spec.md, data-model.md, contracts/, research.md, and quickstart.md.

## Response snapshot

Generated `specs/008-advanced-task-features/tasks.md` with 40 tasks across 7 phases:

- **Phase 1: Setup** (3 tasks) — Tag/TaskTag models, tag schemas, Task model enums/columns
- **Phase 2: Foundational** (5 tasks) — Extend event payload, request/response schemas, model registration
- **Phase 3: US1 Priority+Tags** (9 tasks) — Tag CRUD service/API, extend task create/update/list/toggle
- **Phase 4: US2 Search/Filter/Sort** (2 tasks) — Dynamic query builder, query params on GET /tasks
- **Phase 5: US3 Due Dates+Reminders** (9 tasks) — reminder-scheduler service (config, schema, polling, FastAPI, Docker), reminder cancellation on complete/delete
- **Phase 6: US4 Recurring Tasks** (3 tasks) — compute_next_due_date(), toggle recurrence logic, delete guard
- **Phase 7: Polish** (9 tasks) — Helm templates, validation, edge cases, Kafka topic

Task distribution by story: US1=9, US2=2, US3=9, US4=3, Setup=3, Foundational=5, Polish=9

Dependencies: Phase 1 → Phase 2 → US1 → US2; Phase 2 → US3 (parallel with US1); US1+US3 → US4 → Phase 7

Parallel opportunities: Phase 1 (3 tasks), US3 new files (5 tasks), Phase 7 new files (4 tasks)

## Outcome

- Impact: Complete task breakdown with 40 executable tasks organized by user story
- Tests: N/A (task generation, no code)
- Files: 1 file created (tasks.md)
- Next prompts: /sp.implement for 008-advanced-task-features
- Reflection: US2 (Search/Filter/Sort) is compact (2 tasks) because the heavy lifting is in the list_tasks() service function — one task for the query builder logic, one for the API endpoint params. US3 and US1 are the largest (9 tasks each) due to new service creation (reminder-scheduler) and extensive CRUD extensions respectively. US4 is compact (3 tasks) because recurrence is implemented within the existing toggle_task() function.

## Evaluation notes (flywheel)

- Failure modes observed: None
- Graders run and results (PASS/FAIL): Format validation PASS (all 40 tasks have checkbox + ID + labels + file paths)
- Prompt variant (if applicable): N/A
- Next experiment (smallest change to try): N/A
