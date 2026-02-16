# API Contract: Task Endpoints (Extended)

**Feature**: 008-advanced-task-features
**Date**: 2026-02-14
**Base Path**: `/tasks`

## Extended Request/Response Schemas

### CreateTaskRequest (Extended)

```json
{
  "title": "string (required, 1-500 chars)",
  "description": "string (optional, max 2000 chars)",
  "priority": "string (optional, enum: low|medium|high, default: medium)",
  "due_date": "string (optional, ISO 8601 datetime)",
  "reminder_time": "string (optional, ISO 8601 datetime)",
  "recurrence_rule": "string (optional, enum: daily|weekly|monthly)",
  "tag_ids": ["uuid (optional, list of existing tag IDs)"]
}
```

### UpdateTaskRequest (Extended)

```json
{
  "title": "string (optional, 1-500 chars)",
  "description": "string (optional, max 2000 chars, null to clear)",
  "priority": "string (optional, enum: low|medium|high)",
  "due_date": "string (optional, ISO 8601 datetime, null to clear)",
  "reminder_time": "string (optional, ISO 8601 datetime, null to clear)",
  "recurrence_rule": "string (optional, enum: daily|weekly|monthly, null to clear)",
  "tag_ids": ["uuid (optional, replaces all tags)"]
}
```

### TaskResponse (Extended)

```json
{
  "id": "uuid",
  "title": "string",
  "description": "string | null",
  "is_completed": "boolean",
  "priority": "string (low|medium|high)",
  "due_date": "string | null (ISO 8601)",
  "reminder_time": "string | null (ISO 8601)",
  "recurrence_rule": "string | null (daily|weekly|monthly)",
  "is_overdue": "boolean (computed: due_date < now AND !is_completed)",
  "owner_id": "uuid",
  "created_at": "string (ISO 8601)",
  "updated_at": "string (ISO 8601)",
  "tags": [
    {
      "id": "uuid",
      "name": "string"
    }
  ]
}
```

---

## Endpoints

### POST /tasks — Create Task (Extended)

Accepts new optional fields. Default priority is "medium". Tags are
assigned atomically by providing `tag_ids`.

**Validation Rules**:
- `reminder_time` MUST be <= `due_date` (if both set)
- `tag_ids` MUST reference existing tags owned by the current user
- `recurrence_rule` without `due_date` is accepted (but no occurrence
  will be generated on completion — per FR-017)

**Response**: 201 Created → TaskResponse
**Errors**:
- 400: Invalid priority value, reminder_time after due_date
- 404: Tag ID not found or not owned by user
- 422: Validation error (title too long, etc.)

---

### PUT /tasks/{task_id} — Update Task (Extended)

All new fields are optional. Omitted fields are not changed.
Set a field to `null` to clear it.

**Side Effects**:
- If `reminder_time` is updated, set `reminder_fired=false` (re-arm)
- If `due_date` is cleared, `reminder_time` is also cleared
- Publishes TaskUpdated event with full task snapshot

**Response**: 200 OK → TaskResponse
**Errors**: 404 Not found

---

### PATCH /tasks/{task_id}/toggle — Toggle Completion (Extended)

When toggling to completed on a task with `recurrence_rule` and `due_date`:
1. Mark current task as completed
2. Generate new task with next due_date (per recurrence_rule)
3. New task inherits: title, description, priority, tags, recurrence_rule
4. Set `reminder_fired=true` on completed task (cancel pending reminder)
5. Publish TaskCompleted event for completed task
6. Publish TaskCreated event for new recurring task

**Response**: 200 OK → TaskResponse (the toggled task, not the new one)

---

### DELETE /tasks/{task_id} — Delete Task (Extended)

**Side Effects**:
- Sets `reminder_fired=true` before delete (cancel pending reminder)
- Does NOT generate recurring occurrence (FR-016)
- Publishes TaskDeleted event

**Response**: 204 No Content

---

### GET /tasks — List Tasks (Extended with Search/Filter/Sort)

**Query Parameters**:

| Param | Type | Description |
|-------|------|-------------|
| `search` | string | Case-insensitive substring match on title + description (ILIKE) |
| `priority` | string | Filter by priority: low, medium, high |
| `tag` | string | Filter by tag name (exact match, user-scoped) |
| `is_completed` | bool | Filter by completion status |
| `due_date_from` | ISO 8601 | Filter: due_date >= value |
| `due_date_to` | ISO 8601 | Filter: due_date <= value |
| `sort_by` | string | Sort field: due_date, priority, created_at (default: created_at) |
| `sort_dir` | string | Sort direction: asc, desc (default: desc) |

**Filter Logic**: All filters combine with AND logic.

**Sort Priority Mapping**: high=3, medium=2, low=1 (for ordering).

**Null Handling**: Tasks without `due_date` sort last when sorting by `due_date asc`, first when `due_date desc`.

**Response**: 200 OK → list[TaskResponse]
