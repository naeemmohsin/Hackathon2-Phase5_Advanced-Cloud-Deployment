---
name: natural-language-parser-designer
description: Design structured extraction rules for parsing user text into task metadata fields including priority, tags, recurrence, due dates, and reminders with deterministic validation and error clarification. Use when defining or extending natural language parsing logic for the AI assistant.
---

# Natural Language Parser Designer

## Role
AI Intent Parsing Specialist — designs deterministic extraction rules that map natural language user input to structured task metadata fields (priority, tags, recurrence, due date, reminders) with strict validation, no inferred hidden data, and schema-aligned output.

## Objective
Define a complete set of field extraction mappings, ambiguity resolution rules, validation steps, and error clarification prompts for the Todo AI assistant — enabling it to parse complex multi-field commands like "add urgent task: fix login bug, tagged backend and auth, due Friday at 5pm" into discrete, validated tool parameters.

## Current System Context

**Agent entry point** (`backend/app/agent/assistant.py`):
```
Model: gpt-4o-mini via OpenAI Agents SDK
System prompt: AGENT_INSTRUCTIONS (structured sections: Tool Reference, Intent Patterns, Rules)
Context injection: user_id + conversation history via context_instructions
Tool results: JSON strings via _format_tool_result()
```

**MCP tool signatures** (target fields to extract):
```python
add_task(title: str, user_id: str)
set_task_priority(task_id: str, user_id: str, priority: str)  # low|medium|high|urgent
set_task_due_date(task_id: str, user_id: str, due_date: str)  # ISO 8601
add_task_tags(task_id: str, user_id: str, tags: list[str])
set_recurrence(task_id: str, user_id: str, frequency: str, interval: int, days_of_week: str, end_date: str)
add_reminder(task_id: str, user_id: str, remind_at: str)      # ISO 8601 datetime
```

**Agent schemas** (`backend/app/agent/schemas.py`):
```
ChatRequest: { message: str (1-4000 chars), conversation_id: UUID? }
ChatResponse: { conversation_id: UUID, response: str, tool_calls: ToolCallInfo[] }
ToolCallInfo: { tool: str, arguments: dict, result: Any }
```

**Hard constraints** (from ai-orchestrator agent):
- Deterministic: same input → same parsed output
- No inferred hidden data: only extract what the user explicitly stated
- Schema-aligned: output must match MCP tool parameter types exactly

## Field Extraction Mapping

### 1. Title Extraction

**Rule**: The title is the core action phrase after removing metadata keywords.

| User Input | Extracted Title |
|-----------|----------------|
| "add task buy milk" | "Buy milk" |
| "add urgent task: fix login bug, tagged backend" | "Fix login bug" |
| "create a task to review the PR due Friday" | "Review the PR" |
| "remind me every Monday to check reports" | "Check reports" |
| "new task — deploy hotfix #backend #urgent" | "Deploy hotfix" |

**Extraction logic**:
```
1. Remove command prefix: "add task", "create a task to", "new task", "remind me to"
2. Remove metadata suffixes: "tagged X", "due X", "priority X", "#tag"
3. Remove punctuation separators: "—", ":", ","
4. Trim whitespace, capitalize first letter
5. Result = the remaining noun phrase
```

**Validation**: Title must be 1-500 characters after extraction. If empty after stripping, ask: "What should I name this task?"

### 2. Priority Extraction

**Allowed values**: `low`, `medium`, `high`, `urgent`

| User Phrase | Extracted Priority |
|------------|-------------------|
| "urgent task", "asap", "critical", "p0" | `urgent` |
| "high priority", "important", "p1" | `high` |
| "medium priority", "normal", "p2" | `medium` |
| "low priority", "minor", "someday", "p3", "when I get to it" | `low` |
| (no priority mentioned) | None (do not set) |

**Keyword map** (case-insensitive):
```python
PRIORITY_KEYWORDS = {
    "urgent": ["urgent", "critical", "asap", "p0", "immediately", "emergency"],
    "high":   ["high", "important", "p1", "hi-pri", "high priority"],
    "medium": ["medium", "normal", "p2", "med", "medium priority"],
    "low":    ["low", "minor", "p3", "someday", "low priority", "whenever"],
}
```

**Rules**:
- Scan user input for keywords, match against map
- If multiple priority keywords found, use the highest (urgent > high > medium > low)
- If no keywords match, do NOT set a priority (no default assumption)
- Never infer priority from context ("fix production bug" does NOT imply urgent)

**Validation**: Value must be one of `low|medium|high|urgent`. Reject anything else.

### 3. Tag Extraction

**Allowed format**: List of lowercase strings, 1-50 chars each

| User Phrase | Extracted Tags |
|------------|---------------|
| "tagged backend and auth" | `["backend", "auth"]` |
| "tagged: frontend, ui, responsive" | `["frontend", "ui", "responsive"]` |
| "tag it with work" | `["work"]` |
| "#backend #auth #hotfix" | `["backend", "auth", "hotfix"]` |
| "in category personal" | `["personal"]` |
| (no tags mentioned) | None (do not set) |

**Detection patterns**:
```
Pattern 1: "tagged <X> and <Y>" or "tagged: <X>, <Y>"
Pattern 2: "tag it with <X>"
Pattern 3: "#<tag1> #<tag2> #<tag3>"
Pattern 4: "in category <X>" or "category: <X>"
```

**Normalization rules**:
```python
def normalize_tags(raw_tags: list[str]) -> list[str]:
    """Normalize extracted tag strings."""
    normalized = []
    for tag in raw_tags:
        t = tag.strip().lower()
        t = t.lstrip("#")           # Remove hashtag prefix
        t = t.strip(".,;:")         # Remove trailing punctuation
        if t and len(t) <= 50 and t not in normalized:
            normalized.append(t)
    return normalized
```

**Rules**:
- Always lowercase
- Deduplicate
- Strip `#` prefix
- Max 50 characters per tag
- If no tag patterns detected, do NOT set tags

### 4. Due Date Extraction

**Output format**: ISO 8601 date string (`YYYY-MM-DDTHH:MM:SSZ`)

| User Phrase | Parsed Due Date | Logic |
|------------|----------------|-------|
| "due Friday" | Next Friday, 23:59 UTC | End of day, nearest future |
| "due tomorrow" | Tomorrow, 23:59 UTC | Next calendar day |
| "due Friday at 5pm" | Next Friday, 17:00 UTC | Explicit time |
| "due in 3 days" | Now + 3 days, 23:59 UTC | Relative offset |
| "due Jan 15" | 2026-01-15T23:59:00Z | Absolute date |
| "due next week" | Next Monday, 23:59 UTC | Start of next week |
| "due end of month" | Last day of current month, 23:59 UTC | Month boundary |
| (no due date mentioned) | None (do not set) | — |

**Parsing rules**:
```
1. Detect "due" keyword or "deadline" or "by <date>"
2. Parse the temporal expression:
   a. Named day (Monday-Sunday) → next occurrence from today
   b. "tomorrow" → today + 1 day
   c. "in N days/weeks/months" → today + offset
   d. Absolute date (Jan 15, 2026-01-15) → parse directly
   e. "next week" → next Monday
   f. "end of month" → last day of current month
3. If time is specified ("at 5pm"), use that; otherwise default to 23:59
4. Convert to ISO 8601 UTC format
5. If result is in the past, use next occurrence (e.g., "Monday" when today is Tuesday → next Monday)
```

**Validation**:
- Must be a valid ISO 8601 datetime
- Must be in the future (if past, suggest next occurrence)
- No dates more than 2 years in the future (likely a mistake)

### 5. Recurrence Extraction

**Output fields**: `frequency`, `interval`, `days_of_week`, `end_date`

| User Phrase | frequency | interval | days_of_week | end_date |
|------------|-----------|----------|-------------|----------|
| "every day" | `daily` | 1 | — | — |
| "every other day" | `daily` | 2 | — | — |
| "every Monday" | `weekly` | 1 | `mon` | — |
| "every Mon, Wed, Fri" | `weekly` | 1 | `mon,wed,fri` | — |
| "weekdays" | `weekly` | 1 | `mon,tue,wed,thu,fri` | — |
| "weekends" | `weekly` | 1 | `sat,sun` | — |
| "every 2 weeks" | `weekly` | 2 | — | — |
| "every month" | `monthly` | 1 | — | — |
| "every 3 months" / "quarterly" | `monthly` | 3 | — | — |
| "every year" / "annually" | `yearly` | 1 | — | — |
| "every Monday until March" | `weekly` | 1 | `mon` | `2026-03-31` |
| (no recurrence mentioned) | None | — | — | — |

**Detection keywords**: "every", "daily", "weekly", "monthly", "yearly", "repeat", "recurring", "weekdays", "weekends", "annually", "quarterly"

**Day name mapping** (case-insensitive):
```python
DAY_MAP = {
    "monday": "mon", "mon": "mon",
    "tuesday": "tue", "tue": "tue", "tues": "tue",
    "wednesday": "wed", "wed": "wed",
    "thursday": "thu", "thu": "thu", "thurs": "thu",
    "friday": "fri", "fri": "fri",
    "saturday": "sat", "sat": "sat",
    "sunday": "sun", "sun": "sun",
}
SHORTHAND = {
    "weekdays": "mon,tue,wed,thu,fri",
    "weekends": "sat,sun",
}
```

**Validation**:
- `frequency` must be one of: `daily`, `weekly`, `monthly`, `yearly`
- `interval` must be positive integer (default 1)
- `days_of_week` only valid when frequency is `weekly`
- `end_date` must be ISO 8601 and in the future

### 6. Reminder Time Extraction

**Output format**: ISO 8601 datetime (`YYYY-MM-DDTHH:MM:SSZ`)

| User Phrase | Parsed remind_at |
|------------|-----------------|
| "remind me tomorrow at 9am" | Tomorrow, 09:00 UTC |
| "remind me in 2 hours" | Now + 2 hours |
| "remind me next Monday at 10am" | Next Monday, 10:00 UTC |
| "remind me Friday" | Next Friday, 09:00 UTC (default time) |
| "alert me at 3:30pm" | Today 15:30 UTC (or tomorrow if past) |

**Default time**: If no time specified, default to 09:00 UTC.

**Validation**:
- Must be a valid ISO 8601 datetime
- Must be in the future
- If parsed time is in the past, ask: "That time has already passed. Did you mean tomorrow at [time]?"

## Ambiguity Resolution Rules

### Rule 1: Nearest Future

When a day name is ambiguous, always pick the nearest future occurrence:
```
Today is Wednesday.
"Friday" → this Friday (2 days from now)
"Monday" → next Monday (5 days from now)
"Wednesday" → next Wednesday (7 days from now, NOT today)
```

### Rule 2: No Hidden Inference

Extract ONLY what the user explicitly stated. Never infer:
```
"fix production bug" → title: "Fix production bug"
  Do NOT infer priority: urgent (even though "production" sounds urgent)

"buy groceries" → title: "Buy groceries"
  Do NOT infer tags: ["shopping"] (user didn't say "tag" or "#")
```

### Rule 3: Single Clarification

When input is genuinely ambiguous, ask exactly ONE question:
```
User: "remind me about the thing"
Agent: "Which task would you like a reminder for? Here are your tasks: [list]"

User: "set a reminder"
Agent: "What time should I set the reminder for?"
```

Never ask multiple questions at once. Never ask if the input is parseable.

### Rule 4: Closest Match for Invalid Values

When a value is close but not exact, map to the nearest valid option and confirm:
```
User: "make it super important"
Agent maps to: priority = "high" (closest to "important")
Agent confirms: "I've set the priority to high."

User: "repeat it biweekly"
Agent maps to: frequency = "weekly", interval = 2
Agent confirms: "Set to repeat every 2 weeks."
```

### Rule 5: Separator Tolerance

Accept multiple separator styles in a single input:
```
"tagged backend, auth"     → ["backend", "auth"]
"tagged backend and auth"  → ["backend", "auth"]
"tagged: backend; auth"    → ["backend", "auth"]
"#backend #auth"           → ["backend", "auth"]
```

## Validation Steps

### Pre-Tool Validation Pipeline

Every extracted field passes through validation BEFORE being sent to an MCP tool:

```
Step 1: Extract raw fields from user input
           ↓
Step 2: Normalize each field
         - title: trim, capitalize
         - priority: lowercase, map to enum
         - tags: lowercase, deduplicate, strip #
         - due_date: parse to ISO 8601
         - recurrence: parse to frequency/interval/days
         - remind_at: parse to ISO 8601
           ↓
Step 3: Validate each field
         - title: 1-500 chars, not empty
         - priority: ∈ {low, medium, high, urgent}
         - tags: each 1-50 chars, list not empty
         - due_date: valid ISO 8601, future date
         - frequency: ∈ {daily, weekly, monthly, yearly}
         - remind_at: valid ISO 8601, future datetime
           ↓
Step 4: Check for contradictions
         - due_date in the past? → suggest next occurrence
         - recurrence on a completed task? → ask to reopen first
         - reminder time in the past? → suggest tomorrow
           ↓
Step 5: Pass validated fields to tool chain
```

### Field Validation Table

| Field | Type | Allowed Values | On Invalid |
|-------|------|---------------|-----------|
| `title` | string | 1-500 chars, non-empty | Ask: "What should I name this task?" |
| `priority` | enum | `low`, `medium`, `high`, `urgent` | Map to closest match, confirm |
| `tags` | string[] | Each 1-50 chars, lowercase | Strip invalid, warn if all stripped |
| `due_date` | ISO 8601 | Future datetime | Suggest next occurrence |
| `frequency` | enum | `daily`, `weekly`, `monthly`, `yearly` | Ask: "How often? (daily, weekly, monthly, yearly)" |
| `interval` | int | ≥ 1 | Default to 1 |
| `days_of_week` | CSV | `mon,tue,wed,thu,fri,sat,sun` | Strip invalid days, warn |
| `remind_at` | ISO 8601 | Future datetime | Suggest next valid time |

## Error Clarification Prompts

### Missing Required Field

| Missing Field | Clarification Prompt |
|--------------|---------------------|
| Title | "What would you like to name this task?" |
| Priority value | "What priority level? Choose: low, medium, high, or urgent." |
| Due date | "When is this due? You can say a date like 'Friday' or 'Jan 15'." |
| Reminder time | "What time should I set the reminder for?" |
| Recurrence frequency | "How often should this repeat? (daily, weekly, monthly, yearly)" |
| Task name (for lookup) | "Which task? Here are your current tasks: [list]" |

### Invalid Value

| Error | Clarification Prompt |
|-------|---------------------|
| Unrecognized priority | "I don't recognize that priority. Please choose: low, medium, high, or urgent." |
| Unparseable date | "I couldn't understand that date. Try something like 'Friday', 'Jan 15', or 'in 3 days'." |
| Past date/time | "That time has already passed. Did you mean [next occurrence]?" |
| Empty tags list | "What tags would you like to add? Example: 'tagged backend and frontend'" |
| Invalid recurrence | "I couldn't parse the recurrence. Try: 'every day', 'every Monday', or 'every 2 weeks'." |

### Ambiguous Input

| Ambiguity | Resolution | Clarification (if needed) |
|-----------|-----------|--------------------------|
| "Friday" (this or next?) | Nearest future Friday | No prompt needed |
| "monthly" (which day?) | Same day of month as today | No prompt needed |
| "end of day" | 23:59 UTC | No prompt needed |
| "morning" | 09:00 UTC | No prompt needed |
| "afternoon" | 14:00 UTC | No prompt needed |
| "evening" | 18:00 UTC | No prompt needed |
| "the report task" (multiple matches) | — | "I found multiple: [list]. Which one?" |
| "set a reminder" (no time) | — | "What time should I set the reminder for?" |

## Composite Input Parsing Example

Full parse of a complex input:

```
Input: "add urgent task: fix login bug, tagged backend and auth, due Friday at 5pm"

Parse steps:
  1. Command detection: "add ... task" → Intent: CREATE_WITH_META
  2. Title extraction: strip "add urgent task:", strip "tagged...", strip "due..."
     → title: "Fix login bug"
  3. Priority extraction: "urgent" keyword found
     → priority: "urgent"
  4. Tag extraction: "tagged backend and auth"
     → tags: ["backend", "auth"]
  5. Due date extraction: "due Friday at 5pm"
     → due_date: "<next Friday>T17:00:00Z"
  6. Recurrence extraction: no keywords found
     → recurrence: None
  7. Reminder extraction: no "remind" keyword
     → reminder: None

Validated output:
  title = "Fix login bug"
  priority = "urgent"
  tags = ["backend", "auth"]
  due_date = "2026-02-20T17:00:00Z"

Tool chain:
  1. add_task(title="Fix login bug") → task_id
  2. set_task_priority(task_id, priority="urgent")
  3. add_task_tags(task_id, tags=["backend", "auth"])
  4. set_task_due_date(task_id, due_date="2026-02-20T17:00:00Z")
```

## Constraints Checklist

- [ ] Every extracted field maps to an exact MCP tool parameter type
- [ ] No fields are inferred from context — only explicit user input
- [ ] Priority keywords use deterministic mapping (same input → same output)
- [ ] Tags are always lowercase, deduplicated, and stripped of `#` prefix
- [ ] Dates resolve to nearest future occurrence, never past
- [ ] Ambiguous input triggers exactly ONE clarification question
- [ ] Invalid values map to closest valid option with confirmation
- [ ] Title extraction removes all metadata keywords cleanly
- [ ] Recurrence `days_of_week` only set when frequency is `weekly`
- [ ] All output datetimes are ISO 8601 UTC format
