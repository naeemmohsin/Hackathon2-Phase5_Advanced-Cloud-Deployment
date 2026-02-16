# Quickstart: Advanced Task Features

**Feature**: 008-advanced-task-features
**Date**: 2026-02-14

## Prerequisites

- Backend running (`uvicorn app.main:app --port 8000`)
- Neon PostgreSQL database accessible
- Valid JWT token for API calls
- Dapr sidecar running (for event publishing)

## 1. Create a Tag

```bash
curl -X POST http://localhost:8000/tags \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name": "work"}'
```

Expected: 201 Created with `{"id": "...", "name": "work", "owner_id": "..."}`

## 2. Create a Task with Priority and Tags

```bash
curl -X POST http://localhost:8000/tasks \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Review quarterly report",
    "description": "Review and approve Q1 financials",
    "priority": "high",
    "due_date": "2026-02-20T17:00:00Z",
    "reminder_time": "2026-02-20T09:00:00Z",
    "tag_ids": ["<tag-id-from-step-1>"]
  }'
```

Expected: 201 Created with full TaskResponse including `is_overdue: false`,
`priority: "high"`, and `tags: [{"id": "...", "name": "work"}]`.

## 3. Search Tasks

```bash
curl "http://localhost:8000/tasks?search=quarterly" \
  -H "Authorization: Bearer $TOKEN"
```

Expected: Returns tasks with "quarterly" in title or description.

## 4. Filter and Sort

```bash
# Filter by priority + sort by due_date ascending
curl "http://localhost:8000/tasks?priority=high&sort_by=due_date&sort_dir=asc" \
  -H "Authorization: Bearer $TOKEN"
```

Expected: Only high-priority tasks, sorted by earliest due date first.

## 5. Create a Recurring Task

```bash
curl -X POST http://localhost:8000/tasks \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Daily standup notes",
    "priority": "medium",
    "due_date": "2026-02-15T09:30:00Z",
    "recurrence_rule": "daily"
  }'
```

## 6. Complete Recurring Task (Generates Next Occurrence)

```bash
curl -X PATCH http://localhost:8000/tasks/<task-id>/toggle \
  -H "Authorization: Bearer $TOKEN"
```

Expected: Task marked as completed. A new task is auto-created with
`due_date: "2026-02-16T09:30:00Z"` and the same title/priority/recurrence_rule.
Check the task list to verify the new occurrence.

## 7. Verify Events (with Dapr)

If audit-consumer is running, check its logs for TaskCreated/TaskUpdated/
TaskCompleted events with the extended payload fields (priority, tags,
due_date, etc.).

## Troubleshooting

- **Tags not found**: Ensure tag IDs belong to the authenticated user
- **Reminder not firing**: Check reminder-scheduler service is running
  and polling interval (default: 30s)
- **Recurring task not created**: Verify the completed task has both
  `recurrence_rule` and `due_date` set
- **Search returns nothing**: ILIKE search is substring-based; check for
  typos in the search query
