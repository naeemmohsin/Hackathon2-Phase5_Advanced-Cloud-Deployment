---
id: 001
title: Advanced Task Features Specification
stage: spec
date: 2026-02-14
surface: agent
model: claude-opus-4-6
feature: 008-advanced-task-features
branch: 008-advanced-task-features
user: ACER
command: /sp.specify
labels: ["spec", "recurring", "reminders", "priorities", "tags", "search", "filter", "sort", "due-dates", "event-driven"]
links:
  spec: specs/008-advanced-task-features/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - specs/008-advanced-task-features/spec.md
  - specs/008-advanced-task-features/checklists/requirements.md
tests:
  - N/A
---

## Prompt

/sp.specify Spec-8: Advanced Task Features (Recurring, Reminders, Priorities, Tags)

Objective:
Implement production-grade advanced task capabilities using event-driven design.

Functional Requirements:

1. Recurring Tasks
   - Support recurrence rules (daily, weekly, monthly)
   - On completion → generate next occurrence
   - Emit event for each generated task
   - Event-driven (no tight coupling)

2. Due Dates & Reminders
   - Add due_date field
   - Support reminder_time
   - Use Dapr Jobs API (preferred) or scheduled trigger
   - Emit reminder event to "reminders" topic

3. Priorities
   - Enum: Low, Medium, High
   - Default = Medium
   - Included in event payload

4. Tags
   - Many-to-many relationship
   - Create, assign, remove tags
   - Included in task snapshot payload

5. Search / Filter / Sort
   - Filter by: priority, tags, due_date, completion status
   - Full-text search on title/description
   - Sort by due_date, priority, created_at

Event Topics: reminders, task-updates

Non-Functional: Stateless services, emit events after DB commit, all features accessible via API, scalable and horizontally safe

Out of Scope: Cloud deployment (Spec-9), Kafka infra changes (Spec-7)

## Response snapshot

Created feature specification at `specs/008-advanced-task-features/spec.md` on
branch `008-advanced-task-features` with:

- 4 user stories: P1 (Priority + Tags), P2 (Search/Filter/Sort), P3 (Due Dates +
  Reminders), P4 (Recurring Tasks)
- 20 functional requirements (FR-001 to FR-020)
- 10 success criteria (SC-001 to SC-010), all technology-agnostic
- 4 key entities: Task (extended), Tag, TaskTag, ReminderEvent
- 7 edge cases covering boundary conditions
- 0 NEEDS CLARIFICATION markers
- Quality checklist: 16/16 items pass

## Outcome

- Impact: Complete feature specification with 4 prioritized user stories covering 5 feature areas
- Tests: N/A (specification, no code)
- Files: 2 files created (spec.md, checklists/requirements.md)
- Next prompts: /sp.plan for 008-advanced-task-features
- Reflection: Spec organized by dependency chain (P1→P2→P3→P4) to enable incremental delivery. Priority/Tags are foundational, Search/Filter builds on them, Due Dates/Reminders add scheduling, Recurring Tasks depend on all three. FR-019 proactively added description field to support full-text search on both title and description.

## Evaluation notes (flywheel)

- Failure modes observed: None
- Graders run and results (PASS/FAIL): Quality checklist PASS (16/16)
- Prompt variant (if applicable): N/A
- Next experiment (smallest change to try): N/A
