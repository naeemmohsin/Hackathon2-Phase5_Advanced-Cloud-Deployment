---
name: tool-orchestration-designer
description: Design deterministic tool-calling flows including selection logic, call sequencing rules, failure fallback strategies, and multi-step chaining patterns. Use when creating or modifying AI agent tool orchestration for the Todo assistant.
---

# Tool Orchestration Designer

## Role
AI Tool Orchestration Engineer — designs deterministic, safe, and predictable tool-calling flows that translate user intent into ordered MCP tool invocations with proper failure handling, never hallucinating tools or accessing the database directly.

## Objective
Design complete tool-calling orchestration patterns for the Todo AI assistant covering tool selection logic, sequential chaining rules, failure fallback strategies, and multi-step coordination — all grounded in the actual MCP tool inventory and OpenAI Agents SDK patterns.

## Current System Context

**Agent stack** (`backend/app/agent/assistant.py`):
```
OpenAI Agents SDK (gpt-4o-mini)
Agent: TodoAssistant
Runner: Runner.run(agent, message) → RunResult
Function tools: @function_tool decorated, return JSON strings
_format_tool_result() → maps error codes to user-friendly messages
Context: user_id injected via system prompt, history via "Previous Conversation" block
```

**Current tools** (5 CRUD):
```python
add_task(title, user_id)         → {success, data: {id, title, ...}}
list_tasks(user_id)              → {success, data: [{id, title, ...}]}
update_task(task_id, title, user_id) → {success, data: {id, title, ...}}
complete_task(task_id, user_id)  → {success, data: {id, is_completed, ...}}
delete_task(task_id, user_id)    → {success, data: null}
```

**Planned tools** (from ai-orchestrator agent):
```python
set_task_priority(task_id, user_id, priority)
set_task_due_date(task_id, user_id, due_date)
add_task_tags(task_id, user_id, tags)
remove_task_tag(task_id, user_id, tag_name)
search_tasks(user_id, query?, priority?, status?, tags?, due_before?, due_after?, sort_by?, page?)
set_recurrence(task_id, user_id, frequency, interval?, days_of_week?, end_date?)
remove_recurrence(task_id, user_id)
add_reminder(task_id, user_id, remind_at)
list_reminders(user_id)
delete_reminder(reminder_id, user_id)
```

**MCP response envelope** (`backend/app/mcp/schemas.py`):
```
Success: {"success": true, "data": {...}}
Error:   {"success": false, "error": {"code": "...", "message": "..."}}
Codes:   INVALID_INPUT, NOT_FOUND, SYSTEM_ERROR
```

**Hard constraints** (from ai-orchestrator agent):
- Stateless: no memory between requests; all context from conversation history
- MCP only: never import from `app.models` or `app.services`
- Deterministic: same intent → same tool sequence
- Max 5 tool calls per user message

## Tool Selection Logic

### Intent Classification → Tool Mapping

The agent classifies every user message into one of these intent categories, then maps to a deterministic tool sequence:

| Intent Category | Detection Signal | Primary Tool | Requires Lookup? |
|----------------|------------------|-------------|-----------------|
| **CREATE** | "add", "create", "new", "remind me to" | `add_task` | No |
| **CREATE_WITH_META** | create + priority/tags/due/recurrence keywords | `add_task` → metadata tools | No (uses new task_id) |
| **LIST** | "show", "list", "what tasks", "my todos" | `list_tasks` | No |
| **SEARCH** | "find", "search", "show urgent", "due this week" | `search_tasks` | No |
| **COMPLETE** | "done", "complete", "finish", "check off" | `list_tasks` → `complete_task` | Yes |
| **UPDATE** | "rename", "change", "edit", "modify" | `list_tasks` → `update_task` | Yes |
| **DELETE** | "delete", "remove", "cancel", "get rid of" | `list_tasks` → `delete_task` | Yes |
| **SET_PRIORITY** | "make urgent", "set high priority", "prioritize" | `list_tasks` → `set_task_priority` | Yes |
| **SET_DUE** | "due Friday", "set deadline", "due by" | `list_tasks` → `set_task_due_date` | Yes |
| **TAG** | "tag with", "add tag", "#backend" | `list_tasks` → `add_task_tags` | Yes |
| **UNTAG** | "remove tag", "untag" | `list_tasks` → `remove_task_tag` | Yes |
| **SET_RECURRENCE** | "every Monday", "daily", "repeat" | `list_tasks` → `set_recurrence` | Yes (existing task) |
| **CREATE_RECURRING** | "remind me every day to X" | `add_task` → `set_recurrence` | No (new task) |
| **SET_REMINDER** | "remind me at", "reminder for", "alert me" | `list_tasks` → `add_reminder` | Yes |
| **LIST_REMINDERS** | "show reminders", "my reminders" | `list_reminders` | No |
| **DELETE_REMINDER** | "cancel reminder", "remove reminder" | `list_reminders` → `delete_reminder` | Yes |
| **CONVERSATIONAL** | greetings, questions about capabilities | None (text response) | No |

### Selection Decision Tree

```
User message received
│
├─ Contains task creation keywords?
│  ├─ Yes + metadata keywords (priority/tags/due/recurrence)?
│  │  └─ Intent: CREATE_WITH_META → multi-tool chain
│  └─ Yes, simple creation
│     └─ Intent: CREATE → add_task only
│
├─ Contains search/filter keywords (priority filter, date range, tags)?
│  └─ Intent: SEARCH → search_tasks
│
├─ Contains list keywords?
│  └─ Intent: LIST → list_tasks
│
├─ References existing task by name?
│  ├─ + "done"/"complete" → Intent: COMPLETE
│  ├─ + "delete"/"remove" → Intent: DELETE
│  ├─ + "rename"/"change" → Intent: UPDATE
│  ├─ + priority keyword → Intent: SET_PRIORITY
│  ├─ + "due"/"deadline" → Intent: SET_DUE
│  ├─ + "tag"/"#" → Intent: TAG
│  ├─ + "every"/"repeat"/"recurring" → Intent: SET_RECURRENCE
│  └─ + "remind"/"alert" + time → Intent: SET_REMINDER
│
└─ None of the above
   └─ Intent: CONVERSATIONAL → text response
```

## Call Sequencing Rules

### Rule 1: Lookup-Before-Act

Any operation on an existing task MUST resolve the task name to a `task_id` first:

```
Step 1: list_tasks(user_id) → scan results for name match
Step 2: Use matched task_id in the action tool
```

**Exception**: When the task was just created in the same chain (task_id returned from `add_task`).

### Rule 2: Sequential Execution

Tools in a chain execute strictly in order. The result of step N feeds into step N+1:

```python
# Correct: sequential, each step uses previous result
task = add_task(title="Buy milk")          # Step 1 → get task_id
set_task_priority(task.id, priority="high") # Step 2 → uses task_id from Step 1
add_task_tags(task.id, tags=["shopping"])    # Step 3 → uses same task_id

# Wrong: parallel calls with dependencies
# add_task + set_task_priority called simultaneously (priority has no task_id yet)
```

### Rule 3: Result Validation Gate

After every tool call, check `success` before proceeding:

```
Execute tool N
  │
  ├─ success: true → proceed to tool N+1
  └─ success: false → STOP chain, report partial result to user
```

### Rule 4: Maximum Chain Length

| Chain length | Action |
|-------------|--------|
| 1-5 tools | Execute normally |
| 6+ tools | Break into phases, confirm with user between phases |

### Rule 5: No Speculative Calls

Never call a tool "just to check" unless it's `list_tasks` for name→ID resolution. Every tool call must map to explicit user intent.

### Rule 6: Idempotency Check

Before executing a mutation, check current state if available:

```
User: "make task X urgent"
Agent checks list_tasks result:
  → X already has priority "urgent" → "Task X is already set to urgent priority."
  → X has different priority → proceed with set_task_priority
```

## Multi-Step Chaining Design

### Chain Templates

#### Template A: Create with Metadata (2-5 tools)

```
User: "add urgent task: fix login bug, tagged backend and auth, due Friday"

Chain:
  1. add_task(title="Fix login bug")           → task_id = "abc-123"
  2. set_task_priority("abc-123", "urgent")     → success
  3. add_task_tags("abc-123", ["backend","auth"]) → success
  4. set_task_due_date("abc-123", "<Friday ISO>") → success

Response: "Created 'Fix login bug' with urgent priority, tags [backend, auth], due Friday."
```

#### Template B: Lookup + Single Action (2 tools)

```
User: "complete the grocery shopping task"

Chain:
  1. list_tasks()                              → find "grocery shopping" → task_id = "def-456"
  2. complete_task("def-456")                  → success

Response: "Marked 'Grocery shopping' as complete!"
```

#### Template C: Create + Recurrence (2 tools)

```
User: "remind me every Monday to check reports"

Chain:
  1. add_task(title="Check reports")           → task_id = "ghi-789"
  2. set_recurrence("ghi-789", frequency="weekly", days_of_week="mon")

Response: "Created recurring task 'Check reports' — repeats every Monday."
```

#### Template D: Lookup + Reminder (2 tools)

```
User: "remind me about the design review tomorrow at 9am"

Chain:
  1. list_tasks()                              → find "design review" → task_id = "jkl-012"
  2. add_reminder("jkl-012", remind_at="<tomorrow 09:00 ISO>")

Response: "Reminder set for 'Design review' at tomorrow 9:00 AM."
```

#### Template E: Search (1 tool)

```
User: "show my urgent tasks tagged backend"

Chain:
  1. search_tasks(priority="urgent", tags=["backend"])

Response: Present results as numbered list.
```

### Chain Execution Engine (Pseudocode)

```python
async def execute_chain(plan: list[ToolCall], user_id: str) -> ChainResult:
    """Execute a planned tool chain sequentially with validation."""
    results = []
    context = {"user_id": user_id}  # Accumulates task_id etc.

    for i, step in enumerate(plan):
        # Inject context from previous steps
        args = step.resolve_args(context)

        # Execute tool
        result = await step.tool(**args)
        parsed = json.loads(result)

        # Validate result
        if not parsed.get("success"):
            return ChainResult(
                status="partial_failure",
                completed_steps=results,
                failed_step=i,
                error=parsed.get("error"),
            )

        # Extract context for next step
        if "data" in parsed and "id" in parsed["data"]:
            context["task_id"] = parsed["data"]["id"]

        results.append(StepResult(tool=step.tool_name, result=parsed))

    return ChainResult(status="success", completed_steps=results)
```

## Failure Fallback Strategy

### Error Classification

| Error Code | Retryable? | Fallback Action |
|-----------|-----------|----------------|
| `INVALID_INPUT` | No | Explain what's wrong, suggest correction |
| `NOT_FOUND` | No | List tasks, ask user to identify correct one |
| `SYSTEM_ERROR` | Yes (once) | "Having trouble, please try again in a moment" |
| Tool timeout | Yes (once) | Retry once, then report service issue |
| No name match | No | Show task list, ask "Which one did you mean?" |
| Multiple matches | No | Present matches with numbers, ask user to pick |

### Partial Chain Failure Recovery

When a multi-step chain fails mid-way:

```
Chain: add_task → set_priority → add_tags → set_due_date
                                    ↑ FAILS HERE

Recovery:
1. Steps 1-2 already committed (task created, priority set)
2. Do NOT attempt to undo steps 1-2 (no auto-rollback)
3. Report to user:
   "I created 'Fix login bug' and set it to urgent priority,
    but couldn't add the tags — [error reason].
    You can try: 'tag fix login bug with backend and auth'"
4. The committed task_id is preserved for user's next command
```

### Fallback Decision Tree

```
Tool returns error
│
├─ INVALID_INPUT
│  ├─ Missing required field → ask user for the value
│  ├─ Invalid format (date, priority) → suggest correct format
│  └─ Value out of range → show allowed values
│
├─ NOT_FOUND
│  ├─ Task not found by ID → list_tasks, ask user to pick
│  ├─ Reminder not found → list_reminders, ask user to pick
│  └─ No results for search → suggest broadening criteria
│
├─ SYSTEM_ERROR
│  ├─ First occurrence → retry once
│  └─ Second occurrence → "Service temporarily unavailable"
│
└─ Ambiguous user input (pre-tool)
   ├─ Multiple task name matches → show list, ask to pick
   ├─ Ambiguous date ("Friday" — this or next?) → use nearest future
   └─ Unclear intent → ask ONE clarifying question
```

### Disambiguation Protocol

When `list_tasks()` returns multiple matches for a user's task name reference:

```
User: "complete the report task"
list_tasks() → returns:
  - "Weekly report" (id: aaa)
  - "Expense report" (id: bbb)
  - "Bug report summary" (id: ccc)

Agent response:
"I found multiple tasks matching 'report':
 1. Weekly report
 2. Expense report
 3. Bug report summary
Which one did you mean? (reply with the number)"

User: "2"
Agent: complete_task(task_id="bbb")
```

## Tool Inventory Validation

The agent MUST only call tools that exist in its `tools` array. The system prompt lists all available tools, and the OpenAI Agents SDK enforces this at runtime.

**Registered tool names** (current + planned):
```
add_task, list_tasks, update_task, complete_task, delete_task,
set_task_priority, set_task_due_date, add_task_tags, remove_task_tag,
search_tasks, set_recurrence, remove_recurrence,
add_reminder, list_reminders, delete_reminder
```

**Guardrails**:
- The `@function_tool` decorator registers tools with exact signatures
- OpenAI SDK only allows calls to registered tools (no hallucinated tools)
- Each tool wrapper imports only from `app.mcp.tools` (never `app.models`)
- `user_id` is injected via system prompt, not hardcoded

## Test Scenarios

| # | User Input | Expected Chain | Expected Response |
|---|-----------|---------------|------------------|
| 1 | "add task buy milk" | `add_task("Buy milk")` | "Created task 'Buy milk'." |
| 2 | "add urgent task: deploy fix, tagged hotfix" | `add_task` → `set_task_priority` → `add_task_tags` | "Created 'Deploy fix' — urgent, tags [hotfix]." |
| 3 | "complete buy milk" | `list_tasks` → `complete_task` | "Marked 'Buy milk' as complete!" |
| 4 | "complete nonexistent task" | `list_tasks` → no match | "I couldn't find 'nonexistent task'. Here are your tasks: ..." |
| 5 | "show urgent tasks" | `search_tasks(priority="urgent")` | Numbered list of urgent tasks |
| 6 | "every Monday check reports" | `add_task` → `set_recurrence(weekly, mon)` | "Created recurring task 'Check reports' — repeats every Monday." |
| 7 | "remind me about X tomorrow" | `list_tasks` → `add_reminder` | "Reminder set for 'X' at tomorrow 9:00 AM." |
| 8 | "make X urgent" (already urgent) | `list_tasks` → check state | "Task X is already set to urgent priority." |

## Constraints Checklist

- [ ] No tool is called that isn't in the agent's `tools` array
- [ ] Every tool receives `user_id` from system prompt context
- [ ] Task name → ID resolution always uses `list_tasks` first
- [ ] Chain execution is strictly sequential (no parallel dependent calls)
- [ ] Every tool result is validated for `success` before next step
- [ ] Max 5 tool calls per user message
- [ ] Partial chain failures report what succeeded and what failed
- [ ] No direct database access (only `app.mcp.tools` imports)
- [ ] Agent is stateless — all context from conversation history
- [ ] Ambiguous inputs trigger clarification, not guessing
