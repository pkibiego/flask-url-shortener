# Flask URL Shortener — Specification

## 1. Project Overview

A minimal, self-contained URL shortener API built with Flask and SQLite. Provides REST endpoints for creating, reading, updating, and deleting short links, plus a redirect endpoint that maps short codes to original URLs and tracks click counts.

**Dependencies:** `flask` only (Python 3.8+). SQLite is in the stdlib.

## 2. Project Structure

Single-file layout for the PoC. All code lives in `app.py`. The database file (`shortener.db`) is auto-created on first run and gitignored.

```
flask-url-shortener/
├── app.py          # Application + routes + DB init + helpers
├── spec.md         # This file
├── .gitignore      # *.db, __pycache__, .venv
├── requirements.txt
└── tests.py        # pytest or unittest suite
```

Rationale for single-file: the entire domain fits in ~175 lines of Python. Splitting into packages adds boilerplate without improving readability for a PoC. If auth, analytics tables, or frontend are added later, migrate to `app/blueprints/models/` layout.

## 3. API Endpoints

Base URL: `http://localhost:5000`

All JSON bodies must have `Content-Type: application/json`.

### 3.1 Create a short link

`POST /api/links`

Request body:
```json
{
  "url": "https://example.com/very/long/path"
}
```

Response (201 Created):
```json
{
  "id": 1,
  "short_code": "a3f9b2",
  "long_url": "https://example.com/very/long/path",
  "created_at": "2024-01-15T09:30:00",
  "clicks": 0
}
```

Errors:
- `400 Bad Request` — missing or invalid URL (not a valid HTTP/HTTPS URL)
- `409 Conflict` — the generated short code already exists (rare; retry once, then 500)

### 3.2 List all links

`GET /api/links`

Query params (optional):
- `limit` — max items (default 20, max 100)
- `offset` — skip N items (default 0)

Response (200 OK):
```json
{
  "total": 42,
  "limit": 20,
  "offset": 0,
  "items": [
    {
      "id": 1,
      "short_code": "a3f9b2",
      "long_url": "https://example.com/very/long/path",
      "created_at": "2024-01-15T09:30:00",
      "clicks": 5
    }
  ]
}
```

### 3.3 Get a single link

`GET /api/links/<id>`

Response (200 OK): same object shape as create.

Errors:
- `404 Not Found` — link ID does not exist

### 3.4 Update a link

`PUT /api/links/<id>`

Request body:
```json
{
  "url": "https://new-example.com/path"
}
```

Response (200 OK): updated link object.

Errors:
- `400 Bad Request` — missing or invalid URL
- `404 Not Found` — link ID does not exist

### 3.5 Delete a link

`DELETE /api/links/<id>`

Response (204 No Content) — empty body.

Errors:
- `404 Not Found` — link ID does not exist

### 3.6 Redirect (resolve short code)

`GET /<short_code>`

Behavior:
- If short_code exists: increment `clicks` by 1, then 302 redirect to `long_url`.
- If short_code does not exist: return `404 Not Found` with JSON error body.

No JSON body on success (it's a redirect).

### 3.7 Stats

`GET /api/stats`

Response (200 OK):
```json
{
  "total_links": 42,
  "total_clicks": 137
}
```

## 4. Database Schema

SQLite, auto-initialized on first request.

```sql
CREATE TABLE IF NOT EXISTS links (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    short_code  TEXT    UNIQUE NOT NULL,
    long_url    TEXT    NOT NULL,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    clicks      INTEGER NOT NULL DEFAULT 0
);
```

Indexes:
- `UNIQUE` on `short_code` (enforced by schema; fast lookup for redirect)
- Implicit index on `id` (primary key)

No additional indexes needed for PoC scale. If links table grows past 100k rows, add an explicit index on `short_code` (the UNIQUE constraint already provides one in SQLite).

## 5. Error Handling Strategy

Use Flask `jsonify` for all error responses. Standard envelope:

```json
{
  "error": "Short description",
  "message": "Human-readable details"
}
```

HTTP status mapping:

| Scenario                  | Status | Example `error` field       |
|---------------------------|--------|-----------------------------|
| Invalid JSON body         | 400    | `invalid_json`              |
| Missing required field      | 400    | `missing_field`             |
| Invalid URL format        | 400    | `invalid_url`               |
| Link not found            | 404    | `not_found`                 |
| Duplicate short code      | 409    | `conflict`                  |
| Unexpected server error     | 500    | `internal_error`            |

Global error handlers (Flask `@app.errorhandler`):
- `404` — for undefined routes and missing resources
- `400` — for malformed requests and validation failures
- `500` — catch-all for unhandled exceptions (log traceback, return generic JSON)

Validation rules:
- URL must match `^https?://[^\s/$.?#].[^\s]*$` (loose but catches common mistakes)
- URL scheme must be `http` or `https`
- `short_code` generation: first 6 chars of truncated SHA-256 of `long_url + timestamp` (collision-resistant for PoC scale)

## 6. Testing Strategy

Test framework: `pytest` + `flask.test_client`

Test categories:

1. **Unit / helper tests**
   - `generate_short_code()` returns 6-char alphanumeric string
   - `is_valid_url()` accepts/rejects known good/bad URLs

2. **Endpoint tests**
   - `POST /api/links` — create with valid URL, reject invalid URL, reject missing body
   - `GET /api/links` — empty list, paginated list
   - `GET /api/links/<id>` — retrieve existing, 404 for missing
   - `PUT /api/links/<id>` — update target URL, reject invalid URL
   - `DELETE /api/links/<id>` — delete existing, 404 for missing, idempotency (second delete still 404)
   - `GET /<code>` — redirect increments clicks, 404 for unknown code
   - `GET /api/stats` — counts are accurate after creates/clicks/deletes

3. **Error handling tests**
   - Invalid JSON body returns 400
   - Undefined route returns 404 with JSON envelope
   - Malformed URL returns 400

4. **DB tests**
   - Database file is created on first run
   - Schema is applied automatically
   - Unique constraint on `short_code` is enforced

Run with: `pytest tests.py -v`

## 7. File-by-File Breakdown

| File            | Purpose                                                          | Approx Lines |
|-----------------|------------------------------------------------------------------|-------------|
| `app.py`        | Flask app, DB init, schema, helpers, all routes, error handlers  | ~175        |
| `tests.py`      | pytest suite covering all endpoints and validation               | ~120        |
| `requirements.txt` | `flask` (and `pytest` for dev)                                 | 2           |
| `.gitignore`    | Ignore `*.db`, `__pycache__`, `.venv`, `*.pyc`                  | 4           |
| `spec.md`       | This specification document                                      | —           |

## 8. Build Order for Builders

1. Bootstrap `app.py` with imports, app factory, and DB init function.
2. Implement `POST /api/links` + `generate_short_code()` + `is_valid_url()`.
3. Implement `GET /<short_code>` redirect with click increment.
4. Implement `GET /api/links` (list) and `GET /api/links/<id>` (detail).
5. Implement `PUT /api/links/<id>` and `DELETE /api/links/<id>`.
6. Implement `GET /api/stats`.
7. Add global error handlers (`400`, `404`, `500`).
8. Write `tests.py` covering all endpoints.
9. Add `requirements.txt` and `.gitignore`, verify `pytest` passes.
10. Final README with quickstart (`python app.py`, `curl` examples).
