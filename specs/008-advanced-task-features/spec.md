# Feature Specification: Advanced Task Features

**Feature Branch**: `008-advanced-task-features`
**Created**: 2026-02-14
**Status**: Draft
**Input**: User description: "Spec-8: Advanced Task Features (Recurring, Reminders, Priorities, Tags)"

## User Scenarios & Testing *(mandatory)*

### User Story 1 — Priority and Tags for Tasks (Priority: P1)

A user sets a priority level (Low, Medium, High) when creating or updating a
task. The user also creates tags and assigns them to tasks for categorization.
When viewing tasks, the user can see priorities and tags at a glance. All event
payloads from Spec-7 are extended to include the new priority and tags fields.

**Why this priority**: Priority and tags are foundational metadata that enhance
every other feature (search, filter, sort, recurring task context). They require
schema changes to the Task model that subsequent stories depend on. Delivering
this first provides immediate user value with minimal infrastructure complexity.

**Independent Test**: Create a task with priority "High" and tags ["work", "urgent"],
then retrieve the task and verify the priority and tags are returned. Update the
priority to "Low", verify the change persists. Remove a tag, verify it is no
longer associated with the task. Create a second task, assign the same tag, and
verify both tasks appear when filtering by that tag.

**Acceptance Scenarios**:

1. **Given** a user creates a new task, **When** no priority is specified,
   **Then** the task is created with default priority "Medium".

2. **Given** a user creates a task with priority "High", **When** the task is
   persisted, **Then** the task's priority is "High" and the TaskCreated event
   payload includes `"priority": "High"`.

3. **Given** a user creates a new tag "work", **When** the tag is persisted,
   **Then** the tag can be assigned to any task owned by that user.

4. **Given** a user assigns tags ["work", "urgent"] to a task, **When** the task
   is retrieved, **Then** the response includes the list of tag names.

5. **Given** a user removes the "urgent" tag from a task, **When** the task is
   retrieved, **Then** only the "work" tag remains associated.

6. **Given** two tasks share the tag "work", **When** a user filters tasks by
   the "work" tag, **Then** both tasks are returned.

7. **Given** a task has priority and tags set, **When** the task is updated or
   completed, **Then** the event payload includes the current priority and tags.

---

### User Story 2 — Search, Filter, and Sort Tasks (Priority: P2)

A user searches, filters, and sorts their task list to find specific items
quickly. Filtering supports priority level, tag(s), due date range, and
completion status. Full-text search works on the task title. Sorting can be
applied by due date, priority, or creation date in ascending or descending order.

**Why this priority**: With potentially hundreds of tasks, users need to locate
relevant items efficiently. This story builds on the priority and tags from US1
and the due_date from US3. However, search and filter on existing fields (title,
is_completed, priority, tags) can be independently tested without US3.

**Independent Test**: Create 5 tasks with varying priorities and tags. Filter by
priority "High" — verify only High-priority tasks return. Search for a keyword
in the title — verify matching tasks appear. Sort by priority descending —
verify High tasks appear first.

**Acceptance Scenarios**:

1. **Given** tasks exist with various priorities, **When** a user filters by
   priority "High", **Then** only tasks with priority "High" are returned.

2. **Given** tasks exist with various tags, **When** a user filters by tag
   "work", **Then** only tasks tagged "work" are returned.

3. **Given** tasks exist with different completion statuses, **When** a user
   filters by `is_completed=false`, **Then** only incomplete tasks are returned.

4. **Given** tasks with titles containing "grocery", **When** a user searches
   for "grocery", **Then** tasks with "grocery" in the title are returned
   (case-insensitive).

5. **Given** tasks exist with various priorities, **When** a user sorts by
   priority descending, **Then** High tasks appear first, then Medium, then Low.

6. **Given** tasks exist with various creation dates, **When** a user sorts by
   created_at ascending, **Then** the oldest tasks appear first.

7. **Given** a user applies both a filter (priority=High) and a sort
   (created_at descending), **When** results are returned, **Then** only
   High-priority tasks appear, sorted newest first.

8. **Given** tasks have due dates set, **When** a user filters by a due date
   range, **Then** only tasks with due dates within the range are returned.

9. **Given** a user sorts by due_date ascending, **When** results are returned,
   **Then** tasks with the earliest due dates appear first, and tasks without
   due dates appear last.

---

### User Story 3 — Due Dates and Reminders (Priority: P3)

A user sets a due date and an optional reminder time on a task. When the reminder
time arrives, the system automatically emits a reminder event. The user can view
tasks sorted by upcoming due dates. Overdue tasks are visually distinguishable
when queried. The reminder event is published to a dedicated "reminders" topic
for future notification processing.

**Why this priority**: Due dates and reminders add significant user value but
require a scheduling mechanism (Dapr Jobs API or equivalent). This is more
complex than priorities/tags and depends on the extended Task model from US1.
Delivering after US1 and US2 ensures the foundational schema is stable.

**Independent Test**: Create a task with due_date set to tomorrow and
reminder_time set to 1 hour before the due date. Verify the task is returned
when filtering by due date range. When the reminder time is reached, verify a
ReminderTriggered event is emitted to the "reminders" topic.

**Acceptance Scenarios**:

1. **Given** a user creates a task, **When** they set a due_date of
   "2026-02-20", **Then** the task is persisted with the due date and the
   TaskCreated event includes the due_date field.

2. **Given** a task has a due_date set, **When** a user sets a reminder_time
   of "2026-02-20T09:00:00Z", **Then** the reminder is scheduled.

3. **Given** a scheduled reminder, **When** the reminder_time arrives, **Then**
   the system emits a ReminderTriggered event to the "reminders" topic
   containing the task_id, user_id, due_date, and task title.

4. **Given** a task's due_date has passed and the task is not completed,
   **When** the user queries their task list, **Then** the task is marked as
   overdue (a computed flag, not a stored value).

5. **Given** a user updates a task's due_date, **When** the update is committed,
   **Then** any previously scheduled reminder is cancelled and a new reminder
   is scheduled for the new reminder_time (if set).

6. **Given** a user completes a task with a pending reminder, **When** the
   completion is committed, **Then** the scheduled reminder is cancelled.

7. **Given** a user creates a task without a due_date, **When** no reminder_time
   is provided, **Then** no reminder is scheduled and the due_date and
   reminder_time fields are null.

---

### User Story 4 — Recurring Tasks (Priority: P4)

A user creates a recurring task with a recurrence rule (daily, weekly, or
monthly). When the user completes a recurring task, the system automatically
generates the next occurrence as a new task with the due date advanced by the
recurrence interval. The new task inherits the original's title, priority, tags,
and recurrence rule. A TaskCreated event is emitted for the newly generated task.

**Why this priority**: Recurring tasks are the most complex feature — they
depend on the due_date field (US3), priority (US1), and tags (US1). The
recurrence logic introduces a new consumer or service-layer hook. Delivering
this last ensures all prerequisite features are stable.

**Independent Test**: Create a recurring daily task with due_date "2026-02-15".
Complete the task. Verify a new task is automatically created with due_date
"2026-02-16", the same title/priority/tags, and the same recurrence rule. Verify
a TaskCreated event is emitted for the new task.

**Acceptance Scenarios**:

1. **Given** a user creates a task with recurrence rule "daily" and due_date
   "2026-02-15", **When** the task is persisted, **Then** the task stores the
   recurrence rule and due date.

2. **Given** a recurring daily task with due_date "2026-02-15", **When** the
   user completes the task, **Then** a new task is automatically created with
   due_date "2026-02-16", the same title, priority, tags, and recurrence rule.

3. **Given** a recurring weekly task with due_date "2026-02-15", **When** the
   user completes the task, **Then** a new task is created with due_date
   "2026-02-22" (7 days later).

4. **Given** a recurring monthly task with due_date "2026-01-31", **When** the
   user completes the task, **Then** a new task is created with due_date
   "2026-02-28" (last day of February, handling month-end correctly).

5. **Given** a recurring task is completed and a new occurrence is generated,
   **When** the new task is persisted, **Then** a TaskCreated event is emitted
   containing the new task's details including recurrence rule.

6. **Given** a user deletes a recurring task (instead of completing it),
   **When** the deletion is committed, **Then** no new occurrence is generated.

7. **Given** a user updates the recurrence rule of a task from "daily" to
   "weekly", **When** the task is next completed, **Then** the new occurrence
   uses the updated "weekly" recurrence rule.

8. **Given** a user removes the recurrence rule from a task, **When** the task
   is completed, **Then** no new occurrence is generated — the task behaves as
   a one-time task.

---

### Edge Cases

- What happens when a user sets a due_date in the past?
  The system MUST accept past due dates (for backlog items). The task is
  immediately flagged as overdue when queried.

- What happens when a user assigns a tag that does not exist?
  The system MUST return an error indicating the tag was not found. Tags must
  be created before they can be assigned.

- What happens when a recurring task with no due_date is completed?
  The system MUST NOT generate a new occurrence — recurrence requires a due_date
  to compute the next occurrence date.

- What happens when multiple tags are assigned in a single request?
  The system MUST handle bulk tag assignment atomically — either all tags are
  assigned or none.

- What happens when the reminder service is unavailable at reminder_time?
  The scheduled job MUST retry per the platform's retry policy. If retries are
  exhausted, the missed reminder is logged but does not block other reminders.

- What happens when a recurring monthly task has due_date on the 31st and the
  next month has fewer days?
  The system MUST clamp to the last day of the target month (e.g., Jan 31 →
  Feb 28 in non-leap years).

- What happens when a user searches with an empty query string?
  The system MUST return all tasks (unfiltered) as if no search was applied.

- What happens when filtering by multiple criteria simultaneously?
  All filters are combined with AND logic — tasks must match all specified
  criteria.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST support a priority field on tasks with values Low,
  Medium, and High. Default priority MUST be Medium.
- **FR-002**: System MUST support a many-to-many relationship between tasks
  and tags. Users MUST be able to create, assign, and remove tags.
- **FR-003**: Tags MUST be scoped per user — a user's tags are not visible to
  other users.
- **FR-004**: System MUST support a due_date field on tasks (optional, nullable).
- **FR-005**: System MUST support a reminder_time field on tasks (optional,
  nullable). The reminder_time MUST be before or equal to the due_date.
- **FR-006**: When reminder_time arrives, the system MUST emit a
  ReminderTriggered event to the "reminders" topic containing task_id, user_id,
  task title, and due_date.
- **FR-007**: System MUST support recurrence rules on tasks with values: daily,
  weekly, monthly (optional, nullable).
- **FR-008**: When a recurring task is completed, the system MUST automatically
  generate the next occurrence as a new task with the due_date advanced by the
  recurrence interval.
- **FR-009**: The generated recurring task MUST inherit the original task's
  title, priority, tags, and recurrence rule.
- **FR-010**: A TaskCreated event MUST be emitted for every auto-generated
  recurring task.
- **FR-011**: System MUST support filtering tasks by: priority, tag(s),
  due_date range, and completion status.
- **FR-012**: System MUST support full-text search on the task title
  (case-insensitive substring match).
- **FR-013**: System MUST support sorting tasks by due_date, priority, and
  created_at in ascending or descending order.
- **FR-014**: All event payloads (TaskCreated, TaskUpdated, TaskCompleted,
  TaskDeleted) MUST be extended to include the task's current priority, tags,
  due_date, reminder_time, and recurrence_rule fields.
- **FR-015**: When a task with a pending reminder is completed or deleted, the
  scheduled reminder MUST be cancelled.
- **FR-016**: Deleting a recurring task MUST NOT generate a new occurrence.
- **FR-017**: Completing a recurring task without a due_date MUST NOT generate
  a new occurrence.
- **FR-018**: All new features (priority, tags, due_date, reminders, recurrence,
  search, filter, sort) MUST be accessible via the existing task API.
- **FR-019**: The description field MUST be added to tasks (optional, nullable,
  max 2000 characters) to support full-text search on both title and description.
- **FR-020**: When computing the next monthly recurrence date, the system MUST
  clamp to the last day of the target month if the original day exceeds the
  month's length.

### Key Entities

- **Task** (extended): Existing task entity with new fields: priority (enum),
  due_date (optional datetime), reminder_time (optional datetime),
  recurrence_rule (optional enum), description (optional text). Relationships
  to Tag via a join table.
- **Tag**: A user-scoped label. Attributes: name (unique per user), owner
  (relationship to user). Many-to-many relationship with Task via TaskTag.
- **TaskTag**: Join entity linking Task and Tag. Attributes: task_id, tag_id.
- **ReminderEvent**: An event emitted to the "reminders" topic when a scheduled
  reminder fires. Contains: event_id, event_type (ReminderTriggered), task_id,
  user_id, task_title, due_date, timestamp.

### Assumptions

- The event-driven architecture from Spec-7 is fully operational — the backend
  publishes events via Dapr Pub/Sub and consumers subscribe to topics.
- The existing `task-events` topic and event schema (v1) from Spec-7 are
  extended additively (new fields added, no breaking changes) per the schema
  evolution rules defined in Spec-7.
- A new "reminders" topic is created for reminder events, following the same
  Dapr Pub/Sub pattern as `task-events`.
- Scheduling for reminders uses Dapr Jobs API (preferred) or a lightweight
  polling mechanism. The exact scheduling mechanism is an implementation detail.
- Full-text search uses database-level substring matching (ILIKE or equivalent).
  Full search engine integration (Elasticsearch, etc.) is out of scope.
- Tags are simple string labels, not hierarchical or nested.
- Priority ordering for sorting: High > Medium > Low.
- Filter combination logic: AND (all filters must match).

### Out of Scope

- Cloud deployment to AKS/GKE/OKE (covered in Spec-9)
- Kafka infrastructure changes (covered in Spec-7)
- Actual notification delivery (email, push, SMS) — this spec only emits
  reminder events; delivery is a future feature
- Tag suggestions or auto-completion
- Recurring tasks with custom intervals (e.g., every 3 days, biweekly)
- Task dependencies or subtasks
- Batch operations on tasks (bulk priority update, bulk tag assignment)

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Users can set, update, and remove priorities on tasks within the
  existing task creation and update flows without additional steps.
- **SC-002**: Users can create, assign, and remove tags from tasks. A task can
  have up to 10 tags, and each tag name is unique per user.
- **SC-003**: Users can search their task list by keyword and receive matching
  results within 1 second for up to 1000 tasks.
- **SC-004**: Users can filter tasks by any combination of priority, tag(s),
  due date range, and completion status. Filters combine with AND logic and
  return results within 1 second.
- **SC-005**: Users can sort task results by due_date, priority, or created_at
  in ascending or descending order.
- **SC-006**: When a user sets a reminder time on a task, the system
  automatically emits a reminder event at the specified time. Reminder
  accuracy is within 60 seconds of the scheduled time.
- **SC-007**: When a user completes a recurring task, a new task instance is
  automatically generated within 2 seconds with the correct next due date,
  inherited properties, and a corresponding TaskCreated event.
- **SC-008**: All extended event payloads include priority, tags, due_date,
  reminder_time, and recurrence_rule without breaking existing consumers.
  Existing consumers that ignore unknown fields continue to function.
- **SC-009**: Monthly recurrence correctly handles month-end clamping (e.g.,
  Jan 31 → Feb 28).
- **SC-010**: Completing or deleting a task with a pending reminder cancels the
  scheduled reminder — no orphaned reminder events are emitted.
