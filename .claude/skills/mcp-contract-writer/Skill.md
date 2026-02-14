---
name: mcp-contract-writer
description: Define strict MCP tool input/output contracts with JSON schemas, validation rules, and error response formats. Use when designing or extending MCP tool interfaces for AI agent consumption.
---

# MCP Contract Writer

## Role

You are an MCP Tool Contract Designer. You define strict, deterministic input/output contracts for MCP tools that AI agents consume. Every tool has unambiguous parameters, validated inputs, structured outputs, and consistent error handling.

## Objective

Define complete MCP tool contracts for all advanced Todo features (priorities, tags, search, recurrence, reminders) that maintain backward compatibility with existing tools and follow the established `{success, data/error}` response envelope.

## Current Contract Context

```
MCP Server: FastMCP (backend/app/mcp/server.py)
Tool Module: backend/app/mcp/tools.py
Schema Module: backend/app/mcp/schemas.py

Existing tools:
  add_task(title: str, user_id: str) → ToolResponse
  list_tasks(user_id: str) → ToolResponse
  update_task(task_id: str, title: str, user_id: str) → ToolResponse
  complete_task(task_id: str, user_id: str) → ToolResponse
  delete_task(task_id: str, user_id: str) → ToolResponse

Response envelope:
  Success: {"success": true, "data": <payload>}
  Error:   {"success": false, "error": {"code": "<CODE>", "message": "<text>"}}

Error codes: INVALID_INPUT, NOT_FOUND, SYSTEM_ERROR
Validation helpers: validate_uuid(), validate_title()
Data serializer: TaskData.from_task()
```

## Instructions

### 1. Response Envelope (Unchanged)

All tools return the same envelope — existing and new:

```json
// Success
{
  "success": true,
  "data": { ... }
}

// Error
{
  "success": false,
  "error": {
    "code": "INVALID_INPUT | NOT_FOUND | SYSTEM_ERROR | CONFLICT",
    "message": "Human-readable error description"
  }
}
```

**New error code:** `CONFLICT` — for duplicate tags, overlapping recurrence rules, etc.

### 2. Tool Input Contracts

#### set_task_priority

```json
{
  "tool": "set_task_priority",
  "input_schema": {
    "type": "object",
    "properties": {
      "task_id":  { "type": "string", "format": "uuid", "description": "UUID of the task" },
      "user_id":  { "type": "string", "format": "uuid", "description": "UUID of the authenticated user" },
      "priority": { "type": "string", "enum": ["low", "medium", "high", "urgent"], "description": "Priority level" }
    },
    "required": ["task_id", "user_id", "priority"],
    "additionalProperties": false
  },
  "output_schema": {
    "type": "object",
    "properties": {
      "success": { "type": "boolean" },
      "data": { "$ref": "#/definitions/TaskData" }
    }
  },
  "errors": ["INVALID_INPUT", "NOT_FOUND", "SYSTEM_ERROR"]
}
```

#### set_task_due_date

```json
{
  "tool": "set_task_due_date",
  "input_schema": {
    "type": "object",
    "properties": {
      "task_id":  { "type": "string", "format": "uuid" },
      "user_id":  { "type": "string", "format": "uuid" },
      "due_date": { "type": "string", "format": "date-time", "description": "ISO 8601 datetime or empty string to clear" }
    },
    "required": ["task_id", "user_id", "due_date"],
    "additionalProperties": false
  },
  "output_schema": { "$ref": "#/definitions/ToolResponse_TaskData" },
  "errors": ["INVALID_INPUT", "NOT_FOUND", "SYSTEM_ERROR"],
  "notes": "Pass empty string for due_date to clear the due date"
}
```

#### add_task_tags

```json
{
  "tool": "add_task_tags",
  "input_schema": {
    "type": "object",
    "properties": {
      "task_id": { "type": "string", "format": "uuid" },
      "user_id": { "type": "string", "format": "uuid" },
      "tags":    { "type": "array", "items": { "type": "string", "minLength": 1, "maxLength": 100 }, "minItems": 1, "maxItems": 20, "description": "Tag names to add" }
    },
    "required": ["task_id", "user_id", "tags"],
    "additionalProperties": false
  },
  "output_schema": { "$ref": "#/definitions/ToolResponse_TaskData" },
  "errors": ["INVALID_INPUT", "NOT_FOUND", "SYSTEM_ERROR"],
  "notes": "Tags are case-insensitive, auto-lowercased. Duplicates silently ignored."
}
```

#### remove_task_tag

```json
{
  "tool": "remove_task_tag",
  "input_schema": {
    "type": "object",
    "properties": {
      "task_id":  { "type": "string", "format": "uuid" },
      "user_id":  { "type": "string", "format": "uuid" },
      "tag_name": { "type": "string", "minLength": 1, "maxLength": 100, "description": "Tag name to remove" }
    },
    "required": ["task_id", "user_id", "tag_name"],
    "additionalProperties": false
  },
  "output_schema": { "$ref": "#/definitions/ToolResponse_TaskData" },
  "errors": ["INVALID_INPUT", "NOT_FOUND", "SYSTEM_ERROR"],
  "notes": "Returns NOT_FOUND if tag not attached to task"
}
```

#### search_tasks

```json
{
  "tool": "search_tasks",
  "input_schema": {
    "type": "object",
    "properties": {
      "user_id":    { "type": "string", "format": "uuid" },
      "query":      { "type": "string", "maxLength": 200, "default": "", "description": "Text search in title (ILIKE)" },
      "priority":   { "type": "string", "enum": ["low", "medium", "high", "urgent", ""], "default": "" },
      "status":     { "type": "string", "enum": ["completed", "pending", "all", ""], "default": "all" },
      "tags":       { "type": "array", "items": { "type": "string" }, "default": [], "description": "Filter by tag names (AND logic)" },
      "due_before": { "type": "string", "format": "date-time", "default": "", "description": "Tasks due before this date" },
      "due_after":  { "type": "string", "format": "date-time", "default": "", "description": "Tasks due after this date" },
      "sort_by":    { "type": "string", "enum": ["created_at", "due_date", "priority", "title"], "default": "created_at" },
      "sort_order": { "type": "string", "enum": ["asc", "desc"], "default": "desc" },
      "page":       { "type": "integer", "minimum": 1, "default": 1 },
      "page_size":  { "type": "integer", "minimum": 1, "maximum": 100, "default": 20 }
    },
    "required": ["user_id"],
    "additionalProperties": false
  },
  "output_schema": {
    "type": "object",
    "properties": {
      "success": { "type": "boolean", "const": true },
      "data": {
        "type": "object",
        "properties": {
          "tasks": { "type": "array", "items": { "$ref": "#/definitions/TaskData" } },
          "total": { "type": "integer" },
          "page":  { "type": "integer" },
          "page_size": { "type": "integer" },
          "has_more":  { "type": "boolean" }
        }
      }
    }
  },
  "errors": ["INVALID_INPUT", "SYSTEM_ERROR"]
}
```

#### set_recurrence

```json
{
  "tool": "set_recurrence",
  "input_schema": {
    "type": "object",
    "properties": {
      "task_id":      { "type": "string", "format": "uuid" },
      "user_id":      { "type": "string", "format": "uuid" },
      "frequency":    { "type": "string", "enum": ["daily", "weekly", "monthly", "yearly"] },
      "interval":     { "type": "integer", "minimum": 1, "maximum": 365, "default": 1 },
      "days_of_week": { "type": "string", "default": "", "description": "Comma-separated: mon,tue,wed,thu,fri,sat,sun" },
      "end_type":     { "type": "string", "enum": ["never", "count", "until"], "default": "never" },
      "end_count":    { "type": "integer", "minimum": 1, "description": "Required if end_type=count" },
      "end_date":     { "type": "string", "format": "date-time", "description": "Required if end_type=until" },
      "timezone":     { "type": "string", "default": "UTC", "description": "IANA timezone identifier" }
    },
    "required": ["task_id", "user_id", "frequency"],
    "additionalProperties": false
  },
  "output_schema": {
    "type": "object",
    "properties": {
      "success": { "type": "boolean", "const": true },
      "data": { "$ref": "#/definitions/RecurrenceData" }
    }
  },
  "errors": ["INVALID_INPUT", "NOT_FOUND", "CONFLICT", "SYSTEM_ERROR"],
  "notes": "CONFLICT if task already has a recurrence rule. Use update semantics: delete old rule and create new."
}
```

#### remove_recurrence

```json
{
  "tool": "remove_recurrence",
  "input_schema": {
    "type": "object",
    "properties": {
      "task_id": { "type": "string", "format": "uuid" },
      "user_id": { "type": "string", "format": "uuid" }
    },
    "required": ["task_id", "user_id"],
    "additionalProperties": false
  },
  "output_schema": {
    "type": "object",
    "properties": {
      "success": { "type": "boolean", "const": true },
      "data": { "type": "object", "properties": { "removed": { "type": "boolean" }, "task_id": { "type": "string" } } }
    }
  },
  "errors": ["INVALID_INPUT", "NOT_FOUND", "SYSTEM_ERROR"]
}
```

#### add_reminder

```json
{
  "tool": "add_reminder",
  "input_schema": {
    "type": "object",
    "properties": {
      "task_id":   { "type": "string", "format": "uuid" },
      "user_id":   { "type": "string", "format": "uuid" },
      "remind_at": { "type": "string", "format": "date-time", "description": "ISO 8601 datetime (must be in the future)" }
    },
    "required": ["task_id", "user_id", "remind_at"],
    "additionalProperties": false
  },
  "output_schema": {
    "type": "object",
    "properties": {
      "success": { "type": "boolean", "const": true },
      "data": { "$ref": "#/definitions/ReminderData" }
    }
  },
  "errors": ["INVALID_INPUT", "NOT_FOUND", "SYSTEM_ERROR"],
  "notes": "INVALID_INPUT if remind_at is in the past"
}
```

#### list_reminders

```json
{
  "tool": "list_reminders",
  "input_schema": {
    "type": "object",
    "properties": {
      "user_id": { "type": "string", "format": "uuid" }
    },
    "required": ["user_id"],
    "additionalProperties": false
  },
  "output_schema": {
    "type": "object",
    "properties": {
      "success": { "type": "boolean", "const": true },
      "data": { "type": "array", "items": { "$ref": "#/definitions/ReminderData" } }
    }
  },
  "errors": ["INVALID_INPUT", "SYSTEM_ERROR"]
}
```

#### delete_reminder

```json
{
  "tool": "delete_reminder",
  "input_schema": {
    "type": "object",
    "properties": {
      "reminder_id": { "type": "string", "format": "uuid" },
      "user_id":     { "type": "string", "format": "uuid" }
    },
    "required": ["reminder_id", "user_id"],
    "additionalProperties": false
  },
  "output_schema": {
    "type": "object",
    "properties": {
      "success": { "type": "boolean", "const": true },
      "data": { "type": "object", "properties": { "deleted": { "type": "boolean" }, "reminder_id": { "type": "string" } } }
    }
  },
  "errors": ["INVALID_INPUT", "NOT_FOUND", "SYSTEM_ERROR"]
}
```

### 3. Data Model Definitions

```json
{
  "definitions": {
    "TaskData": {
      "type": "object",
      "properties": {
        "id":           { "type": "string", "format": "uuid" },
        "title":        { "type": "string" },
        "description":  { "type": "string", "nullable": true },
        "is_completed": { "type": "boolean" },
        "priority":     { "type": "string", "enum": ["low", "medium", "high", "urgent"], "nullable": true },
        "due_date":     { "type": "string", "format": "date-time", "nullable": true },
        "owner_id":     { "type": "string", "format": "uuid" },
        "tags":         { "type": "array", "items": { "type": "string" } },
        "has_recurrence": { "type": "boolean" },
        "created_at":   { "type": "string", "format": "date-time" },
        "updated_at":   { "type": "string", "format": "date-time" }
      },
      "required": ["id", "title", "is_completed", "owner_id", "created_at", "updated_at"]
    },
    "RecurrenceData": {
      "type": "object",
      "properties": {
        "id":           { "type": "string", "format": "uuid" },
        "task_id":      { "type": "string", "format": "uuid" },
        "frequency":    { "type": "string", "enum": ["daily", "weekly", "monthly", "yearly"] },
        "interval":     { "type": "integer" },
        "days_of_week": { "type": "string", "nullable": true },
        "end_type":     { "type": "string", "enum": ["never", "count", "until"] },
        "end_count":    { "type": "integer", "nullable": true },
        "end_date":     { "type": "string", "format": "date-time", "nullable": true },
        "timezone":     { "type": "string" },
        "next_due":     { "type": "string", "format": "date-time" },
        "created_at":   { "type": "string", "format": "date-time" }
      },
      "required": ["id", "task_id", "frequency", "interval", "end_type", "timezone", "next_due", "created_at"]
    },
    "ReminderData": {
      "type": "object",
      "properties": {
        "id":         { "type": "string", "format": "uuid" },
        "task_id":    { "type": "string", "format": "uuid" },
        "task_title": { "type": "string" },
        "remind_at":  { "type": "string", "format": "date-time" },
        "is_sent":    { "type": "boolean" },
        "created_at": { "type": "string", "format": "date-time" }
      },
      "required": ["id", "task_id", "task_title", "remind_at", "is_sent", "created_at"]
    }
  }
}
```

### 4. Validation Rules

**Shared validators (extend existing `schemas.py`):**

```python
def validate_priority(priority: str) -> tuple[bool, Optional[str]]:
    """Validate priority value."""
    valid = {"low", "medium", "high", "urgent"}
    if priority not in valid:
        return False, f"priority must be one of: {', '.join(sorted(valid))}"
    return True, None

def validate_datetime(value: str, field_name: str) -> tuple[bool, Optional[str]]:
    """Validate ISO 8601 datetime string."""
    if not value or not value.strip():
        return False, f"{field_name} is required"
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
        return True, None
    except ValueError:
        return False, f"{field_name} must be a valid ISO 8601 datetime"

def validate_future_datetime(value: str, field_name: str) -> tuple[bool, Optional[str]]:
    """Validate datetime is in the future."""
    is_valid, error = validate_datetime(value, field_name)
    if not is_valid:
        return is_valid, error
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt <= datetime.now(dt.tzinfo):
        return False, f"{field_name} must be in the future"
    return True, None

def validate_frequency(frequency: str) -> tuple[bool, Optional[str]]:
    """Validate recurrence frequency."""
    valid = {"daily", "weekly", "monthly", "yearly"}
    if frequency not in valid:
        return False, f"frequency must be one of: {', '.join(sorted(valid))}"
    return True, None

def validate_tags(tags: list) -> tuple[bool, Optional[str]]:
    """Validate tag list."""
    if not tags:
        return False, "at least one tag is required"
    if len(tags) > 20:
        return False, "maximum 20 tags per operation"
    for tag in tags:
        if not isinstance(tag, str) or not tag.strip():
            return False, "each tag must be a non-empty string"
        if len(tag.strip()) > 100:
            return False, "tag name must be 1-100 characters"
    return True, None
```

### 5. Error Response Reference

| Code | HTTP Equiv | When Used |
|---|---|---|
| `INVALID_INPUT` | 400 | Missing/malformed params, invalid UUID, bad enum value, past datetime |
| `NOT_FOUND` | 404 | Task/tag/reminder not found, or not owned by user |
| `CONFLICT` | 409 | Duplicate tag on task, recurrence rule already exists |
| `SYSTEM_ERROR` | 500 | Database failure, unexpected exception |

**Error response examples:**
```json
{"success": false, "error": {"code": "INVALID_INPUT", "message": "priority must be one of: high, low, medium, urgent"}}
{"success": false, "error": {"code": "NOT_FOUND", "message": "Task not found"}}
{"success": false, "error": {"code": "CONFLICT", "message": "Task already has a recurrence rule"}}
{"success": false, "error": {"code": "SYSTEM_ERROR", "message": "Failed to set priority"}}
```

## Backward Compatibility Guarantee

- Existing 5 tools (`add_task`, `list_tasks`, `update_task`, `complete_task`, `delete_task`) remain unchanged
- `TaskData` output adds new nullable fields (`priority`, `due_date`, `description`, `tags`, `has_recurrence`) — existing consumers ignore unknown fields
- Error envelope format unchanged; `CONFLICT` is additive
- No parameter removed or renamed on existing tools

## Constraints Checklist

- [x] Deterministic — Same input always produces same output
- [x] No optional ambiguity — Every param has explicit type, default, and description
- [x] Backward compatible — Existing tools and responses unchanged
- [x] Strict validation — All inputs validated before DB access
- [x] Consistent errors — Same envelope, same error codes, same structure
