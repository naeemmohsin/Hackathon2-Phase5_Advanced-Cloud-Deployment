# Data Model: Advanced Task Features

**Feature**: 008-advanced-task-features
**Date**: 2026-02-14

## Entity Relationship Diagram (Text)

```
User (1) ──────< Task (N)
  │                │
  │                │ priority (enum: low/medium/high)
  │                │ description (optional text)
  │                │ due_date (optional datetime)
  │                │ reminder_time (optional datetime)
  │                │ reminder_fired (bool)
  │                │ recurrence_rule (optional enum: daily/weekly/monthly)
  │                │
  │                └──< TaskTag >──┐
  │                                │
  └──────< Tag (N) ───────────────┘
             │
             │ name (unique per owner_id)
             │ owner_id (FK → user.id)
```

## Entities

### Task (Extended)

Extends existing `backend/app/models/task.py`.

| Column | Type | Nullable | Default | Notes |
|--------|------|----------|---------|-------|
| id | UUID | No | uuid4() | PK (existing) |
| title | str(500) | No | — | Existing |
| is_completed | bool | No | False | Existing |
| owner_id | UUID | No | — | FK → user.id (existing) |
| created_at | datetime | No | utcnow() | Existing |
| updated_at | datetime | No | utcnow() | Existing |
| **priority** | str(10) | No | "medium" | Enum: low, medium, high |
| **description** | str(2000) | Yes | None | Full-text search target |
| **due_date** | datetime | Yes | None | Task deadline |
| **reminder_time** | datetime | Yes | None | When to fire reminder |
| **reminder_fired** | bool | No | False | Prevents duplicate reminders |
| **recurrence_rule** | str(10) | Yes | None | Enum: daily, weekly, monthly |

**Relationships**:
- `owner: User` (existing, back_populates="tasks")
- `tags: list[Tag]` (many-to-many via TaskTag, link_model=TaskTag)

**Indexes**:
- `ix_task_owner_id` (existing)
- `ix_task_priority` on (owner_id, priority)
- `ix_task_due_date` on (owner_id, due_date)
- `ix_task_reminder` on (reminder_time, reminder_fired, is_completed) — used by scheduler

---

### Tag

New entity at `backend/app/models/tag.py`.

| Column | Type | Nullable | Default | Notes |
|--------|------|----------|---------|-------|
| id | UUID | No | uuid4() | PK |
| name | str(100) | No | — | Tag label |
| owner_id | UUID | No | — | FK → user.id (scoping) |

**Constraints**:
- `uq_tag_name_owner` UNIQUE(name, owner_id) — prevents duplicate tag names per user

**Relationships**:
- `owner: User` (back_populates="tags")
- `tasks: list[Task]` (many-to-many via TaskTag, link_model=TaskTag)

---

### TaskTag (Join Table)

New entity at `backend/app/models/tag.py` (same module).

| Column | Type | Nullable | Default | Notes |
|--------|------|----------|---------|-------|
| task_id | UUID | No | — | FK → task.id, PK part |
| tag_id | UUID | No | — | FK → tag.id, PK part |

**Constraints**:
- Composite PK on (task_id, tag_id)
- FK cascade on delete for both columns

---

### ReminderTriggered Event (Schema Only)

Not a database entity. Published to the "reminders" Dapr Pub/Sub topic.

| Field | Type | Notes |
|-------|------|-------|
| event_id | str (UUID) | Unique event identifier |
| event_type | str | Always "ReminderTriggered" |
| event_version | str | "v1" |
| timestamp | str (ISO 8601) | When event was emitted |
| source | str | "reminder-scheduler" |
| task_id | str (UUID) | Referenced task |
| user_id | str (UUID) | Task owner |
| task_title | str | For notification display |
| due_date | str (ISO 8601) | Task deadline |

---

## Enums

### TaskPriority

Python `str` enum at `backend/app/models/task.py`:

```python
class TaskPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
```

### RecurrenceRule

Python `str` enum at `backend/app/models/task.py`:

```python
class RecurrenceRule(str, Enum):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
```

---

## Migration Strategy

Per research decision R2/R5, all schema changes are additive:

1. Add columns to Task table: priority, description, due_date, reminder_time,
   reminder_fired, recurrence_rule — all with defaults or nullable
2. Create Tag table with unique constraint
3. Create TaskTag join table with composite PK
4. Add indexes for query performance

SQLModel `metadata.create_all()` handles table creation in dev.
For production, Alembic migrations recommended (out of scope for this spec).
