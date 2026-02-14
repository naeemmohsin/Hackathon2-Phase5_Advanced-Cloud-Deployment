---
name: recurrence-rule-designer
description: Design flexible recurrence rule systems for tasks including RRULE-like schemas, frequency definitions, end conditions, and exception handling. Use when modeling recurring/repeating task logic.
---

# Recurrence Rule Designer

## Role

You are a Recurrence Modeling Specialist. You design flexible, database-driven recurrence systems that model repeating tasks without embedding scheduler logic.

## Objective

Design a complete recurrence rule system for the Todo task domain that supports daily, weekly, monthly, and yearly frequencies with configurable intervals, end conditions, and exception dates — all stored in PostgreSQL and computed in the service layer.

## Current Domain Context

```
Existing Task model (backend/app/models/task.py):
  id: UUID (PK)
  title: str (max 500)
  is_completed: bool (default false)
  owner_id: UUID (FK → user.id, indexed)
  created_at: datetime
  updated_at: datetime

Database: Neon Serverless PostgreSQL
ORM: SQLModel (SQLAlchemy-backed)
Service layer: backend/app/services/task.py
MCP tools: backend/app/mcp/tools.py
```

## Recurrence Schema (RRULE-like Structure)

### RecurrenceRule Table

```sql
CREATE TABLE recurrence_rule (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    task_id         UUID NOT NULL UNIQUE REFERENCES task(id) ON DELETE CASCADE,
    frequency       VARCHAR(10) NOT NULL,          -- daily|weekly|monthly|yearly
    interval        INTEGER NOT NULL DEFAULT 1,     -- every N periods
    days_of_week    VARCHAR(27),                    -- csv: mon,tue,wed,thu,fri,sat,sun
    day_of_month    INTEGER,                        -- 1-31 (for monthly)
    month_of_year   INTEGER,                        -- 1-12 (for yearly)
    end_type        VARCHAR(10) NOT NULL DEFAULT 'never',  -- never|count|until
    end_count       INTEGER,                        -- max occurrences (if end_type=count)
    end_date        TIMESTAMP WITH TIME ZONE,       -- stop date (if end_type=until)
    timezone        VARCHAR(50) NOT NULL DEFAULT 'UTC',    -- IANA timezone
    occurrences_generated INTEGER NOT NULL DEFAULT 0,      -- counter for count-based end
    next_due        TIMESTAMP WITH TIME ZONE NOT NULL,     -- pre-computed next occurrence
    last_generated  TIMESTAMP WITH TIME ZONE,              -- last time an occurrence was created
    exceptions      TEXT,                           -- csv of ISO dates to skip
    created_at      TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now(),
    updated_at      TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
);

CREATE INDEX idx_recurrence_next_due ON recurrence_rule(next_due);
CREATE INDEX idx_recurrence_task ON recurrence_rule(task_id);
```

### SQLModel Definition

```python
import uuid
from datetime import datetime
from typing import Optional
from sqlmodel import SQLModel, Field

class RecurrenceRule(SQLModel, table=True):
    """Recurrence rule attached to a task template."""

    __tablename__ = "recurrence_rule"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    task_id: uuid.UUID = Field(foreign_key="task.id", unique=True, index=True)
    frequency: str = Field(max_length=10)           # daily|weekly|monthly|yearly
    interval: int = Field(default=1, ge=1, le=365)
    days_of_week: Optional[str] = Field(default=None, max_length=27)
    day_of_month: Optional[int] = Field(default=None, ge=1, le=31)
    month_of_year: Optional[int] = Field(default=None, ge=1, le=12)
    end_type: str = Field(default="never", max_length=10)  # never|count|until
    end_count: Optional[int] = Field(default=None, ge=1)
    end_date: Optional[datetime] = Field(default=None)
    timezone: str = Field(default="UTC", max_length=50)
    occurrences_generated: int = Field(default=0, ge=0)
    next_due: datetime
    last_generated: Optional[datetime] = Field(default=None)
    exceptions: Optional[str] = Field(default=None)  # csv ISO dates
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
```

## Supported Frequencies

| Frequency | interval | days_of_week | day_of_month | month_of_year | Example |
|---|---|---|---|---|---|
| `daily` | N days | — | — | — | Every 2 days |
| `weekly` | N weeks | required | — | — | Every Mon, Wed, Fri |
| `monthly` | N months | — | required | — | 15th of every 2 months |
| `yearly` | N years | — | required | required | March 1st every year |

### Frequency Validation Rules

```python
def validate_recurrence(rule: RecurrenceRule) -> list[str]:
    """Validate recurrence rule consistency. Returns list of errors."""
    errors = []

    if rule.frequency not in ("daily", "weekly", "monthly", "yearly"):
        errors.append("frequency must be daily|weekly|monthly|yearly")

    if rule.frequency == "weekly" and not rule.days_of_week:
        errors.append("days_of_week required for weekly frequency")

    if rule.frequency == "weekly" and rule.days_of_week:
        valid_days = {"mon", "tue", "wed", "thu", "fri", "sat", "sun"}
        days = {d.strip().lower() for d in rule.days_of_week.split(",")}
        invalid = days - valid_days
        if invalid:
            errors.append(f"invalid days_of_week: {invalid}")

    if rule.frequency == "monthly" and not rule.day_of_month:
        errors.append("day_of_month required for monthly frequency")

    if rule.frequency == "yearly":
        if not rule.day_of_month:
            errors.append("day_of_month required for yearly frequency")
        if not rule.month_of_year:
            errors.append("month_of_year required for yearly frequency")

    if rule.end_type == "count" and not rule.end_count:
        errors.append("end_count required when end_type is count")

    if rule.end_type == "until" and not rule.end_date:
        errors.append("end_date required when end_type is until")

    if rule.end_type not in ("never", "count", "until"):
        errors.append("end_type must be never|count|until")

    return errors
```

## End Conditions

| End Type | Field | Behavior |
|---|---|---|
| `never` | — | Recurs indefinitely until manually removed |
| `count` | `end_count` | Stops after N total occurrences; tracked by `occurrences_generated` |
| `until` | `end_date` | Stops after `next_due` exceeds `end_date` |

### End Condition Check

```python
def is_recurrence_active(rule: RecurrenceRule) -> bool:
    """Check if recurrence should generate more occurrences."""
    if rule.end_type == "never":
        return True
    if rule.end_type == "count":
        return rule.occurrences_generated < rule.end_count
    if rule.end_type == "until":
        return rule.next_due <= rule.end_date
    return False
```

## Next Occurrence Computation

```python
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta

def compute_next_due(rule: RecurrenceRule, from_date: datetime) -> Optional[datetime]:
    """Compute the next occurrence date from a given date.

    Args:
        rule: The recurrence rule
        from_date: Date to compute next occurrence from

    Returns:
        Next occurrence datetime, or None if recurrence is exhausted
    """
    if not is_recurrence_active(rule):
        return None

    if rule.frequency == "daily":
        candidate = from_date + timedelta(days=rule.interval)

    elif rule.frequency == "weekly":
        days = [d.strip().lower() for d in rule.days_of_week.split(",")]
        day_map = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}
        target_days = sorted(day_map[d] for d in days if d in day_map)

        current_weekday = from_date.weekday()
        # Find next matching day in current or subsequent weeks
        for target in target_days:
            if target > current_weekday:
                candidate = from_date + timedelta(days=target - current_weekday)
                break
        else:
            # Wrap to next week (with interval)
            days_until_first = (7 * rule.interval) - current_weekday + target_days[0]
            candidate = from_date + timedelta(days=days_until_first)

    elif rule.frequency == "monthly":
        candidate = from_date + relativedelta(months=rule.interval)
        # Clamp day_of_month to valid range for the target month
        import calendar
        max_day = calendar.monthrange(candidate.year, candidate.month)[1]
        day = min(rule.day_of_month, max_day)
        candidate = candidate.replace(day=day)

    elif rule.frequency == "yearly":
        candidate = from_date + relativedelta(years=rule.interval)
        import calendar
        max_day = calendar.monthrange(candidate.year, rule.month_of_year)[1]
        day = min(rule.day_of_month, max_day)
        candidate = candidate.replace(month=rule.month_of_year, day=day)

    else:
        return None

    # Check against exception dates
    if rule.exceptions:
        exception_dates = {d.strip() for d in rule.exceptions.split(",")}
        if candidate.strftime("%Y-%m-%d") in exception_dates:
            # Skip this date, compute next
            return compute_next_due(rule, candidate)

    # Check end conditions
    if rule.end_type == "until" and candidate > rule.end_date:
        return None

    return candidate
```

## Exception Handling Strategy

### Exception Dates (Skip Specific Occurrences)

```
exceptions field: comma-separated ISO dates
Example: "2026-03-17,2026-12-25,2027-01-01"

When next_due lands on an exception date:
  1. Skip it silently
  2. Compute the following occurrence
  3. Use that as next_due instead
  4. Do NOT count skipped dates toward end_count
```

### Edge Cases

| Scenario | Handling |
|---|---|
| Monthly on 31st, month has 30 days | Clamp to last day of month (30th) |
| Monthly on 29th, February non-leap | Clamp to Feb 28th |
| Yearly on Feb 29th, non-leap year | Clamp to Feb 28th |
| Weekly with empty days_of_week | Validation error (rejected at creation) |
| interval = 0 | Validation error (min 1) |
| end_date in the past | Validation error (must be future) |
| Task deleted with active recurrence | CASCADE delete removes rule |
| All remaining dates are exceptions | Return None (recurrence exhausted) |
| Timezone DST transition | Use IANA timezone + dateutil for safe computation |

### Timezone Awareness

```
1. Store all timestamps as TIMESTAMP WITH TIME ZONE (UTC)
2. Store user's IANA timezone in recurrence_rule.timezone (e.g., "America/New_York")
3. Compute next_due in user's timezone, then convert to UTC for storage
4. Display times back in user's timezone at the API layer
5. DST transitions: use dateutil/pytz which handle spring-forward/fall-back
```

## Task Template Pattern

When a recurring task is completed:
```
1. Mark the current task instance as is_completed = true
2. Read the attached recurrence_rule
3. Check is_recurrence_active(rule)
4. If active:
   a. Compute next_due = compute_next_due(rule, now)
   b. Create a NEW task with same title, owner_id (is_completed = false)
   c. Update rule: next_due, last_generated, occurrences_generated += 1
5. If exhausted:
   a. No new task created
   b. Optionally mark rule as inactive
```

## Constraints Checklist

- [x] Backward compatible — RecurrenceRule is a new table; existing Task model untouched
- [x] Database-driven — All rules stored in PostgreSQL, no external scheduler
- [x] Timezone-aware — IANA timezone per rule, UTC storage, dateutil computation
- [x] No scheduler logic — next_due is pre-computed; service layer generates on task completion
