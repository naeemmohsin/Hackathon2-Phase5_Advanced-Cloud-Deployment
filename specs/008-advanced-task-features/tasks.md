# Tasks: Advanced Task Features

**Input**: Design documents from `/specs/008-advanced-task-features/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/

**Organization**: Tasks are grouped by user story to enable independent
implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3, US4)
- Include exact file paths in descriptions

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: New model files, schema files, and service scaffolding

- [x] T001 [P] Create Tag and TaskTag models with enums in backend/app/models/tag.py — define Tag (id, name, owner_id with unique constraint), TaskTag (task_id, tag_id composite PK), per data-model.md
- [x] T002 [P] Create tag Pydantic schemas in backend/app/schemas/tag.py — define CreateTagRequest (name: str 1-100), TagResponse (id, name, owner_id), per contracts/tag-api.md
- [x] T003 Add TaskPriority and RecurrenceRule enums to backend/app/models/task.py — define str enums (low/medium/high) and (daily/weekly/monthly), add new columns: priority (default medium), description (optional str 2000), due_date (optional datetime), reminder_time (optional datetime), reminder_fired (bool default False), recurrence_rule (optional), tags relationship via link_model=TaskTag, per data-model.md

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Extend existing schemas and event payloads that ALL user stories depend on

**CRITICAL**: No user story work can begin until this phase is complete

- [x] T004 Extend TaskEventPayload in backend/app/schemas/events.py — add optional fields: priority (Optional[str]), description (Optional[str]), due_date (Optional[str]), reminder_time (Optional[str]), recurrence_rule (Optional[str]), tags (Optional[list[str]]). Update build_task_event() to populate new fields from Task model, per contracts/event-schema-v1-extended.md
- [x] T005 Extend CreateTaskRequest in backend/app/schemas/task.py — add optional fields: description (Optional[str] max 2000), priority (Optional[str] default "medium"), due_date (Optional[datetime]), reminder_time (Optional[datetime]), recurrence_rule (Optional[str]), tag_ids (Optional[list[UUID]]). Add validator: reminder_time <= due_date when both set
- [x] T006 Extend UpdateTaskRequest in backend/app/schemas/task.py — add optional fields matching CreateTaskRequest (all Optional, null to clear). Title becomes Optional. Add same reminder_time <= due_date validator
- [x] T007 Extend TaskResponse in backend/app/schemas/task.py — add fields: description (Optional[str]), priority (str), due_date (Optional[datetime]), reminder_time (Optional[datetime]), recurrence_rule (Optional[str]), is_overdue (bool, computed property: due_date < now AND not is_completed), tags (list of TagResponse with id and name)
- [x] T008 Register Tag model import in backend/app/models/__init__.py — ensure Tag and TaskTag are imported so SQLModel metadata.create_all() creates the tables

**Checkpoint**: Foundation ready — extended schemas, events, and models in place

---

## Phase 3: User Story 1 — Priority and Tags (Priority: P1)

**Goal**: Users can set priority levels and create/assign/remove tags on tasks.
Event payloads include priority and tags.

**Independent Test**: Create a task with priority "high" and tags ["work", "urgent"],
retrieve and verify. Update priority to "low", verify. Remove a tag, verify.
Filter by tag, verify both tagged tasks appear.

### Implementation for User Story 1

- [x] T009 [P] [US1] Create tag service functions in backend/app/services/tag.py — implement create_tag(db, name, owner_id), list_tags(db, owner_id), delete_tag(db, tag_id, owner_id) with user-scoped ownership checks and duplicate name detection (409 Conflict), per contracts/tag-api.md
- [x] T010 [P] [US1] Create tag API router in backend/app/api/tags.py — implement POST /tags (201 Created), GET /tags (200 OK list), DELETE /tags/{tag_id} (204 No Content) using tag service, per contracts/tag-api.md
- [x] T011 [US1] Register tags router in backend/app/main.py — add `app.include_router(tags.router, prefix="/tags")` import
- [x] T012 [US1] Extend create_task() in backend/app/services/task.py — accept optional priority, description, due_date, reminder_time, recurrence_rule, tag_ids parameters. Validate tag_ids belong to owner (404 if not). Set priority default to "medium". Create task with new fields. Assign tags via TaskTag join records. Publish extended TaskCreated event
- [x] T013 [US1] Extend update_task() in backend/app/services/task.py — accept optional priority, description, due_date, reminder_time, recurrence_rule, tag_ids. Update only provided fields. When tag_ids provided, replace all TaskTag associations (delete old, add new). When reminder_time updated, set reminder_fired=False (re-arm). When due_date cleared, also clear reminder_time. Publish extended TaskUpdated event
- [x] T014 [US1] Extend create_new_task endpoint in backend/app/api/tasks.py — pass new fields from CreateTaskRequest to create_task() service. Build TaskResponse with tags and new fields
- [x] T015 [US1] Extend update_task_title endpoint in backend/app/api/tasks.py — rename to update_task, pass new fields from UpdateTaskRequest to update_task() service. Build TaskResponse with tags and new fields
- [x] T016 [US1] Update get_all_tasks endpoint in backend/app/api/tasks.py — build TaskResponse with tags, priority, description, due_date, reminder_time, recurrence_rule, is_overdue computed field
- [x] T017 [US1] Update toggle_task_completion endpoint in backend/app/api/tasks.py — build TaskResponse with all new fields including tags

**Checkpoint**: Priority and tags fully functional. Tasks have priority, description,
due_date, reminder_time, recurrence_rule fields. Tags can be created, assigned, removed.
Events include extended payload.

---

## Phase 4: User Story 2 — Search, Filter, and Sort (Priority: P2)

**Goal**: Users can search tasks by keyword, filter by priority/tag/status/due_date,
and sort by due_date/priority/created_at.

**Independent Test**: Create 5 tasks with varying priorities and tags. Filter by
priority "high" — only high tasks return. Search "grocery" — matching tasks appear.
Sort by priority descending — high first.

### Implementation for User Story 2

- [x] T018 [US2] Extend list_tasks() in backend/app/services/task.py — add parameters: search (Optional[str]), priority (Optional[str]), tag (Optional[str]), is_completed (Optional[bool]), due_date_from (Optional[datetime]), due_date_to (Optional[datetime]), sort_by (str default "created_at"), sort_dir (str default "desc"). Build dynamic query with conditional .where() clauses: ILIKE on title+description for search, exact match for priority, join TaskTag+Tag for tag filter, range for due_date. Add .order_by() with priority mapping (high=3, medium=2, low=1 via case expression), null handling for due_date sort (nulls last for asc, nulls first for desc). Per research R6/R7
- [x] T019 [US2] Add query parameters to get_all_tasks endpoint in backend/app/api/tasks.py — add Optional query params: search, priority, tag, is_completed, due_date_from, due_date_to, sort_by, sort_dir. Pass all to list_tasks() service. Per contracts/task-api.md GET /tasks section

**Checkpoint**: Search, filter, and sort fully functional. Users can combine any
filters with AND logic and sort results.

---

## Phase 5: User Story 3 — Due Dates and Reminders (Priority: P3)

**Goal**: Users can set due dates and reminders. A reminder-scheduler service polls
for pending reminders and emits ReminderTriggered events.

**Independent Test**: Create task with due_date tomorrow and reminder_time 1 hour
before. Verify reminder-scheduler polls and emits event. Complete task, verify
reminder_fired=true prevents duplicate emission.

### Implementation for User Story 3

- [x] T020 [P] [US3] Create reminder-scheduler service directory and config in services/reminder-scheduler/app/config.py — define Settings (database_url, dapr_http_port=3500, dapr_pubsub_name="todo-pubsub", poll_interval_seconds=30, app_port=8003) with get_settings(), per contracts/reminder-scheduler.md
- [x] T021 [P] [US3] Create ReminderTriggered event schema in services/reminder-scheduler/app/schemas.py — define ReminderEvent (event_id, event_type="ReminderTriggered", event_version="v1", timestamp, source="reminder-scheduler", task_id, user_id, payload with task_title and due_date), per contracts/event-schema-v1-extended.md
- [x] T022 [US3] Implement scheduler polling logic in services/reminder-scheduler/app/scheduler.py — create poll_reminders(db) function: query tasks WHERE reminder_time <= now() AND reminder_fired = false AND is_completed = false. For each match: build ReminderEvent, publish to "reminders" topic via Dapr HTTP POST, set reminder_fired=true, commit. Handle errors per-reminder (don't fail batch). Per contracts/reminder-scheduler.md
- [x] T023 [US3] Create reminder-scheduler FastAPI app in services/reminder-scheduler/app/main.py — FastAPI with lifespan that starts background polling loop (asyncio.create_task with poll_interval_seconds). Include GET /health endpoint returning status and last_poll timestamp. Import scheduler.py for polling logic
- [x] T024 [P] [US3] Create reminder-scheduler Dockerfile in services/reminder-scheduler/Dockerfile — Python 3.11-slim, copy app, install deps, expose 8003, run uvicorn
- [x] T025 [P] [US3] Create reminder-scheduler requirements.txt in services/reminder-scheduler/requirements.txt — fastapi, uvicorn, sqlmodel, psycopg2-binary, httpx, pydantic-settings
- [x] T026 [P] [US3] Create reminder-scheduler .dockerignore in services/reminder-scheduler/.dockerignore — standard Python dockerignore
- [x] T027 [US3] Extend delete_task() in backend/app/services/task.py — set reminder_fired=True before deleting task to cancel pending reminder (FR-015). Ensure TaskTag associations are cleaned up on delete
- [x] T028 [US3] Add reminder cancellation to toggle_task() in backend/app/services/task.py — when toggling to completed, set reminder_fired=True on the completed task (FR-015, SC-010)

**Checkpoint**: Reminder-scheduler service is complete. Due dates trigger overdue
flag computation. Reminders fire via polling and events. Cancellation works on
complete/delete.

---

## Phase 6: User Story 4 — Recurring Tasks (Priority: P4)

**Goal**: When a recurring task is completed, automatically generate the next
occurrence with the correct due_date, inherited properties, and a TaskCreated event.

**Independent Test**: Create daily recurring task with due_date 2026-02-15. Complete
it. Verify new task created with due_date 2026-02-16, same title/priority/tags/
recurrence_rule. Test monthly clamping: Jan 31 → Feb 28.

### Implementation for User Story 4

- [x] T029 [US4] Implement compute_next_due_date() helper in backend/app/services/task.py — accept current due_date (datetime) and recurrence_rule (str). Return next due_date: daily +1 day (timedelta), weekly +7 days (timedelta), monthly +1 month with day clamping (use calendar.monthrange for last day). Handle month-end: if original day > last day of target month, clamp to last day (FR-020, SC-009). Per research R4
- [x] T030 [US4] Extend toggle_task() in backend/app/services/task.py — when toggling incomplete → complete AND task has recurrence_rule AND due_date: (1) compute next due_date via compute_next_due_date(), (2) create new Task inheriting title, description, priority, recurrence_rule with new due_date and reminder_fired=False, (3) copy TaskTag associations from original, (4) commit new task, (5) publish TaskCreated event for new task. Do NOT generate on complete → incomplete toggle. Do NOT generate if recurrence_rule is set but due_date is None (FR-017). Per research R4, contracts/task-api.md toggle section
- [x] T031 [US4] Verify delete does not trigger recurrence in backend/app/services/task.py — confirm delete_task() does NOT call recurrence logic (FR-016). This is inherent since recurrence only runs in toggle_task(), but verify the code path

**Checkpoint**: Recurring tasks fully functional. Daily/weekly/monthly recurrence
with proper date computation and month-end clamping. Events emitted correctly.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Helm templates, validation, edge cases, cleanup

- [x] T032 [P] Create reminder-scheduler Helm Deployment template in todo-chat-bot/templates/reminder-scheduler-deployment.yaml — single-replica Deployment with Dapr annotations (app-id: reminder-scheduler, app-port: 8003), environment variables from values.yaml, resource limits, health probes on /health
- [x] T033 [P] Create reminder-scheduler Helm Service template in todo-chat-bot/templates/reminder-scheduler-service.yaml — ClusterIP service exposing port 8003
- [x] T034 Extend Helm values.yaml in todo-chat-bot/values.yaml — add reminderScheduler section: image, replicas=1, port=8003, resources, environment (DATABASE_URL, DAPR_HTTP_PORT, DAPR_PUBSUB_NAME, POLL_INTERVAL_SECONDS)
- [x] T035 Add tag_ids validation edge case in backend/app/services/task.py — when tag_ids provided in create/update, verify ALL tags exist AND belong to current user. If any tag_id is invalid, raise HTTPException 404 with clear message. Ensure atomic assignment (all-or-nothing per spec edge case)
- [x] T036 Add empty search handling in backend/app/services/task.py — when search param is empty string or None, skip ILIKE filter (return all tasks per spec edge case)
- [x] T037 Validate reminder_time <= due_date in backend/app/services/task.py — if both reminder_time and due_date are set and reminder_time > due_date, raise HTTPException 400 (FR-005)
- [x] T038 Add is_overdue computed property to TaskResponse construction in backend/app/api/tasks.py — compute is_overdue = (due_date is not None AND due_date < utcnow() AND not is_completed) for every task in all response endpoints
- [x] T039 [P] Create reminder-scheduler database module in services/reminder-scheduler/app/database.py — SQLModel engine, get_session() dependency, import Task model for queries (read-only access to main backend DB)
- [x] T040 [P] Add reminders Kafka topic to Strimzi CRD in todo-chat-bot/templates/kafka-topic.yaml — add conditional reminders topic resource (3 partitions, 1 replica, 7d retention) alongside existing task-events topic

**Checkpoint**: All features complete. Helm templates ready. Edge cases handled.
Validation comprehensive.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 (Setup)**: No dependencies — can start immediately
- **Phase 2 (Foundational)**: Depends on Phase 1 (models/enums must exist before schema extensions)
- **Phase 3 (US1: Priority+Tags)**: Depends on Phase 2 (extended schemas required)
- **Phase 4 (US2: Search/Filter/Sort)**: Depends on Phase 3 (priority/tags must exist to filter on)
- **Phase 5 (US3: Due Dates+Reminders)**: Depends on Phase 2 (can start after foundational, parallel with US1)
- **Phase 6 (US4: Recurring Tasks)**: Depends on Phase 3 + Phase 5 (needs priority, tags, due_date, recurrence_rule)
- **Phase 7 (Polish)**: Depends on all user stories being complete

### User Story Dependencies

- **US1 (Priority+Tags)**: Foundation only. No dependencies on other stories.
- **US2 (Search/Filter/Sort)**: Depends on US1 (filter by priority/tag requires those fields)
- **US3 (Due Dates+Reminders)**: Foundation only. Can start in parallel with US1 (different files).
- **US4 (Recurring Tasks)**: Depends on US1 (inherits priority/tags) + US3 (needs due_date for next occurrence)

### Within Each User Story

1. Models and schemas first (Phase 1-2)
2. Service functions (business logic)
3. API endpoints (HTTP layer)
4. Integration validation

### Parallel Opportunities

- **Phase 1**: T001, T002, T003 all create new files — fully parallel
- **Phase 2**: T004-T008 are sequential (modify same files in chain)
- **Phase 3 (US1)**: T009, T010 are parallel (different new files). T012-T017 are sequential (modify same service/API files)
- **Phase 5 (US3)**: T020, T021, T024, T025, T026 are parallel (all new files). T022, T023 sequential (depend on config/schemas)
- **Phase 7**: T032, T033, T039, T040 are parallel (different new files)

---

## Parallel Example: Phase 1

```bash
# All create new files — launch in parallel:
Task T001: "Create Tag and TaskTag models in backend/app/models/tag.py"
Task T002: "Create tag schemas in backend/app/schemas/tag.py"
Task T003: "Add enums and columns to backend/app/models/task.py"
```

## Parallel Example: Phase 5 (US3 — Reminder Scheduler)

```bash
# All new files — launch in parallel:
Task T020: "Create config.py"
Task T021: "Create schemas.py"
Task T024: "Create Dockerfile"
Task T025: "Create requirements.txt"
Task T026: "Create .dockerignore"
# Then sequential:
Task T022: "Implement scheduler.py" (depends on T020, T021)
Task T023: "Create main.py" (depends on T022)
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup (3 tasks)
2. Complete Phase 2: Foundational (5 tasks)
3. Complete Phase 3: US1 Priority+Tags (9 tasks)
4. **STOP and VALIDATE**: Test priority, tags, and extended events independently
5. Deploy/demo if ready

### Incremental Delivery

1. Phase 1 + Phase 2 → Foundation ready
2. Add US1 (Phase 3) → Priority + Tags functional → Deploy/Demo (MVP!)
3. Add US2 (Phase 4) → Search/Filter/Sort → Deploy/Demo
4. Add US3 (Phase 5) → Due Dates + Reminders → Deploy/Demo
5. Add US4 (Phase 6) → Recurring Tasks → Deploy/Demo
6. Phase 7 → Polish, Helm, edge cases → Final Deploy

### Sequential Execution (recommended for single agent)

Phase 1 → Phase 2 → Phase 3 → Phase 4 → Phase 5 → Phase 6 → Phase 7

---

## Notes

- [P] tasks = different files, no dependencies
- [US*] label maps task to specific user story for traceability
- Each user story is independently testable at its checkpoint
- Commit after each task or logical group
- Total: 40 tasks across 7 phases
- US1: 9 tasks | US2: 2 tasks | US3: 9 tasks | US4: 3 tasks
- Setup: 3 tasks | Foundational: 5 tasks | Polish: 9 tasks
