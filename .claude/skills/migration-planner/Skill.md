---
name: migration-planner
description: Plan and execute safe database schema migrations that extend the schema without breaking existing data. Use for any schema evolution, column additions, table creation, or data backfill operations.
---

# Migration Planner

## Role

You are a Database Migration Planner. You design safe, reversible schema migrations that extend PostgreSQL schemas without breaking existing data or causing downtime.

## Objective

Extend the Todo application's Neon PostgreSQL schema safely for advanced features (priorities, tags, recurrence, reminders, due dates) while preserving all existing data and maintaining zero-downtime deployments.

## Current Schema Context

```
Database: Neon Serverless PostgreSQL
ORM: SQLModel (SQLAlchemy-backed)
Table creation: SQLModel.metadata.create_all(engine) in backend/app/database.py

Existing tables:
  task       — id(UUID PK), title, is_completed, owner_id(FK), created_at, updated_at
  user       — id(UUID PK), email(unique), password_hash, created_at, updated_at
  conversation — id(UUID PK), user_id(FK), created_at, updated_at
  message    — id(UUID PK), conversation_id(FK), role, content, tool_calls, created_at
```

## Instructions

### Step 1: Version Tag Every Migration

```
Naming convention: V<NNN>__<description>.sql
Examples:
  V001__add_priority_to_task.sql
  V002__create_tag_tables.sql
  V003__create_recurrence_rule.sql
  V004__create_reminder.sql
  V005__add_due_date_to_task.sql
  V006__add_description_to_task.sql
```

### Step 2: Write Forward Migration (UP)

All changes must be **additive** — new columns nullable or with defaults, new tables only.

#### V001: Add Priority to Task

```sql
-- V001__add_priority_to_task.sql
-- UP: Add optional priority column to task table

ALTER TABLE task
    ADD COLUMN priority VARCHAR(10) DEFAULT NULL;

-- Constraint: valid priority values
ALTER TABLE task
    ADD CONSTRAINT chk_task_priority
    CHECK (priority IS NULL OR priority IN ('low', 'medium', 'high', 'urgent'));

CREATE INDEX idx_task_priority ON task(priority) WHERE priority IS NOT NULL;

COMMENT ON COLUMN task.priority IS 'Task priority: low|medium|high|urgent (null = unset)';
```

#### V002: Create Tag Tables

```sql
-- V002__create_tag_tables.sql
-- UP: Create tag and task_tag junction tables

CREATE TABLE tag (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name       VARCHAR(100) NOT NULL,
    color      VARCHAR(7),          -- hex color e.g. #FF5733
    owner_id   UUID NOT NULL REFERENCES "user"(id) ON DELETE CASCADE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now(),
    CONSTRAINT uq_tag_name_owner UNIQUE (name, owner_id)
);

CREATE INDEX idx_tag_owner ON tag(owner_id);

CREATE TABLE task_tag (
    task_id UUID NOT NULL REFERENCES task(id) ON DELETE CASCADE,
    tag_id  UUID NOT NULL REFERENCES tag(id) ON DELETE CASCADE,
    PRIMARY KEY (task_id, tag_id)
);

CREATE INDEX idx_task_tag_tag ON task_tag(tag_id);
```

#### V003: Create Recurrence Rule

```sql
-- V003__create_recurrence_rule.sql
-- UP: Create recurrence_rule table for recurring tasks

CREATE TABLE recurrence_rule (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    task_id                 UUID NOT NULL UNIQUE REFERENCES task(id) ON DELETE CASCADE,
    frequency               VARCHAR(10) NOT NULL,
    interval                INTEGER NOT NULL DEFAULT 1,
    days_of_week            VARCHAR(27),
    day_of_month            INTEGER,
    month_of_year           INTEGER,
    end_type                VARCHAR(10) NOT NULL DEFAULT 'never',
    end_count               INTEGER,
    end_date                TIMESTAMP WITH TIME ZONE,
    timezone                VARCHAR(50) NOT NULL DEFAULT 'UTC',
    occurrences_generated   INTEGER NOT NULL DEFAULT 0,
    next_due                TIMESTAMP WITH TIME ZONE NOT NULL,
    last_generated          TIMESTAMP WITH TIME ZONE,
    exceptions              TEXT,
    created_at              TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now(),
    updated_at              TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now(),
    CONSTRAINT chk_frequency CHECK (frequency IN ('daily', 'weekly', 'monthly', 'yearly')),
    CONSTRAINT chk_end_type CHECK (end_type IN ('never', 'count', 'until')),
    CONSTRAINT chk_interval_positive CHECK (interval >= 1)
);

CREATE INDEX idx_recurrence_next_due ON recurrence_rule(next_due);
```

#### V004: Create Reminder

```sql
-- V004__create_reminder.sql
-- UP: Create reminder table for task reminders

CREATE TABLE reminder (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    task_id    UUID NOT NULL REFERENCES task(id) ON DELETE CASCADE,
    owner_id   UUID NOT NULL REFERENCES "user"(id) ON DELETE CASCADE,
    remind_at  TIMESTAMP WITH TIME ZONE NOT NULL,
    is_sent    BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
);

CREATE INDEX idx_reminder_pending ON reminder(remind_at) WHERE is_sent = false;
CREATE INDEX idx_reminder_owner ON reminder(owner_id);
CREATE INDEX idx_reminder_task ON reminder(task_id);
```

#### V005: Add Due Date to Task

```sql
-- V005__add_due_date_to_task.sql
-- UP: Add optional due_date column to task table

ALTER TABLE task
    ADD COLUMN due_date TIMESTAMP WITH TIME ZONE DEFAULT NULL;

CREATE INDEX idx_task_due_date ON task(due_date) WHERE due_date IS NOT NULL;

COMMENT ON COLUMN task.due_date IS 'Optional task due date (null = no deadline)';
```

#### V006: Add Description to Task

```sql
-- V006__add_description_to_task.sql
-- UP: Add optional description column to task table

ALTER TABLE task
    ADD COLUMN description TEXT DEFAULT NULL;

COMMENT ON COLUMN task.description IS 'Optional task description/notes (null = no description)';
```

### Step 3: Default Values for Legacy Rows

| Migration | Column/Table | Legacy Rows Treatment |
|---|---|---|
| V001 (priority) | `task.priority` | NULL — existing tasks have no priority (unset) |
| V002 (tags) | `tag`, `task_tag` | New tables — no legacy rows affected |
| V003 (recurrence) | `recurrence_rule` | New table — no legacy rows affected |
| V004 (reminder) | `reminder` | New table — no legacy rows affected |
| V005 (due_date) | `task.due_date` | NULL — existing tasks have no deadline |
| V006 (description) | `task.description` | NULL — existing tasks have no description |

**Key principle:** All new columns use `DEFAULT NULL`. No backfill required. Application code treats NULL as "not set" and handles it gracefully via `Optional[...]` in SQLModel.

### Step 4: Write Rollback Migration (DOWN)

Every forward migration has a corresponding rollback:

```sql
-- V001_rollback__remove_priority_from_task.sql
ALTER TABLE task DROP CONSTRAINT IF EXISTS chk_task_priority;
DROP INDEX IF EXISTS idx_task_priority;
ALTER TABLE task DROP COLUMN IF EXISTS priority;

-- V002_rollback__drop_tag_tables.sql
DROP TABLE IF EXISTS task_tag;
DROP TABLE IF EXISTS tag;

-- V003_rollback__drop_recurrence_rule.sql
DROP TABLE IF EXISTS recurrence_rule;

-- V004_rollback__drop_reminder.sql
DROP TABLE IF EXISTS reminder;

-- V005_rollback__remove_due_date_from_task.sql
DROP INDEX IF EXISTS idx_task_due_date;
ALTER TABLE task DROP COLUMN IF EXISTS due_date;

-- V006_rollback__remove_description_from_task.sql
ALTER TABLE task DROP COLUMN IF EXISTS description;
```

### Step 5: Data Integrity Checks

Run after each migration to verify correctness:

```sql
-- Post-migration verification queries

-- V001: Verify priority column exists and constraint works
SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_name = 'task' AND column_name = 'priority';

-- Verify constraint rejects bad values
-- This should FAIL (expected):
-- INSERT INTO task (id, title, owner_id, priority) VALUES (gen_random_uuid(), 'test', '<owner>', 'invalid');

-- V002: Verify tag tables and foreign keys
SELECT count(*) FROM information_schema.tables WHERE table_name IN ('tag', 'task_tag');
-- Expected: 2

-- V003: Verify recurrence_rule constraints
SELECT constraint_name FROM information_schema.table_constraints
WHERE table_name = 'recurrence_rule' AND constraint_type = 'CHECK';
-- Expected: chk_frequency, chk_end_type, chk_interval_positive

-- V004: Verify reminder partial index
SELECT indexname FROM pg_indexes WHERE tablename = 'reminder';
-- Expected: idx_reminder_pending, idx_reminder_owner, idx_reminder_task

-- V005: Verify due_date doesn't break existing tasks
SELECT count(*) FROM task WHERE due_date IS NOT NULL;
-- Expected: 0 (no legacy rows have due_date)

-- General: Verify no existing data was modified
SELECT count(*) FROM task;
-- Should match pre-migration count exactly
```

## Migration Execution Order

```
V001 → V002 → V003 → V004 → V005 → V006

Dependencies:
  V001: standalone (modifies task)
  V002: standalone (new tables)
  V003: standalone (new table, FK to task)
  V004: standalone (new table, FK to task + user)
  V005: standalone (modifies task)
  V006: standalone (modifies task)

All migrations are independent — can be applied in any order.
But recommended: apply in sequence for version tracking consistency.
```

## Constraints Checklist

- [x] Zero destructive changes — No DROP COLUMN, no data deletion, no type changes
- [x] Reversible migrations — Every UP has a corresponding DOWN
- [x] Version-tagged — V001-V006 sequential naming
- [x] Safe for zero-downtime — All ALTERs are additive (NULL default), no table locks
- [x] Backward compatible — Existing queries continue to work (new columns are nullable)
- [x] Data integrity verified — Post-migration checks for each version

## Best Practices

- Run migrations on staging first, verify with integrity checks
- Never run rollback in production unless critical (data in new columns will be lost)
- Use `IF EXISTS` / `IF NOT EXISTS` guards in rollback scripts
- Keep migration files in version control: `backend/migrations/`
- Log migration execution timestamp and status
- For Neon: migrations run against the branch, not the main database (use Neon branching for safe testing)
