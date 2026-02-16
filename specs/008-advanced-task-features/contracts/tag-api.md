# API Contract: Tag Endpoints

**Feature**: 008-advanced-task-features
**Date**: 2026-02-14
**Base Path**: `/tags`

## Schemas

### CreateTagRequest

```json
{
  "name": "string (required, 1-100 chars)"
}
```

### TagResponse

```json
{
  "id": "uuid",
  "name": "string",
  "owner_id": "uuid"
}
```

---

## Endpoints

### POST /tags — Create Tag

Creates a new tag scoped to the authenticated user.

**Validation**:
- `name` must be 1-100 characters
- `name` must be unique for this user (case-insensitive comparison)

**Response**: 201 Created → TagResponse
**Errors**:
- 400: Tag name empty or too long
- 409: Tag with this name already exists for this user

---

### GET /tags — List User's Tags

Returns all tags owned by the authenticated user, sorted alphabetically.

**Response**: 200 OK → list[TagResponse]

---

### DELETE /tags/{tag_id} — Delete Tag

Deletes a tag and removes all task-tag associations.

**Validation**:
- Tag must exist and be owned by the current user
- TaskTag join records are cascade-deleted

**Response**: 204 No Content
**Errors**: 404 Tag not found or not owned

---

## Tag Assignment (via Task Endpoints)

Tags are assigned to tasks through the task creation and update endpoints:

- `POST /tasks` with `tag_ids: [uuid, ...]` — assigns tags on creation
- `PUT /tasks/{id}` with `tag_ids: [uuid, ...]` — replaces all tags

Tag assignment is atomic: if any tag_id is invalid or not owned by the
user, the entire operation fails with 404.
