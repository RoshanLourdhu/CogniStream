# CogniStream Backend

FastAPI backend foundation for **CogniStream** (*Developer Flow-State and Cognitive Load Analytics*).

> **Temporary Storage Note:** Activity events submitted to `POST /api/v1/activities` are currently stored **in memory for the current application session only**. Persistent storage (e.g., ClickHouse) will be integrated in a future milestone.

## Project Structure

```text
backend/
├── app/
│   ├── __init__.py
│   ├── main.py                  # FastAPI app initialization & router wiring
│   ├── api/
│   │   ├── __init__.py
│   │   └── routes/
│   │       ├── __init__.py
│   │       ├── health.py        # GET /health endpoint
│   │       └── activities.py    # POST & GET /api/v1/activities endpoints
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py            # Environment-backed application settings
│   │   └── exceptions.py        # Domain exceptions & global error handlers
│   ├── models/
│   │   ├── __init__.py
│   │   └── activity.py          # Pydantic schemas & validation rules
│   └── services/
│       ├── __init__.py
│       └── activity_service.py  # In-memory session activity service
├── tests/
│   ├── test_health.py
│   └── test_activities.py
├── .env.example
├── README.md
└── requirements.txt
```

## Python Environment Setup

1. Navigate to the `backend` directory:

   ```bash
   cd backend
   ```

2. Create and activate a virtual environment:

   ```bash
   python -m venv .venv
   # Windows (PowerShell)
   .\.venv\Scripts\Activate.ps1
   # macOS / Linux
   source .venv/bin/activate
   ```

3. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

4. (Optional) Copy `.env.example` to `.env` and adjust settings if needed:

   ```bash
   cp .env.example .env
   ```

## Starting the FastAPI Server

Run Uvicorn from inside the `backend` directory:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Interactive API documentation is available at:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## API Endpoints

### `GET /health`
Returns application health status, service name, version, environment, and UTC timestamp.

### `POST /api/v1/activities`
Validates and ingests a developer activity event into the current application session.

Supported `source` values: `github`, `slack`, `jira`, `vscode`.

#### Sample JSON Request

```json
{
  "event_id": "evt-001",
  "developer_id": "dev-roshan",
  "source": "github",
  "event_type": "pull_request_opened",
  "timestamp": "2026-12-14T10:15:30Z",
  "application": "GitHub",
  "activity_details": {
    "repository": "RoshanLourdhu/CogniStream",
    "pr_number": 12
  }
}
```

### `GET /api/v1/activities`
Returns all developer activity events received during the current application session (`storage_mode: "in-memory (session-only)"`).

## Validation & Duplicate Detection

- **Required Fields (`event_id`, `developer_id`, `event_type`, `application`):** Must be non-empty, non-whitespace strings (up to 255 characters).
- **Activity Source (`source`):** Must be one of `github`, `slack`, `jira`, or `vscode`.
- **Timestamp (`timestamp`):** Must be a valid ISO-8601 datetime string (numeric/boolean or blank values are rejected).
- **Activity Details (`activity_details`):** Must be a JSON-compatible object (`dict`) with non-empty string keys.
- **Duplicate Event Detection:** `ActivityService` tracks ingested `event_id` values in the current session. Submitting an existing `event_id` is rejected with `409 Conflict` and is not stored twice.

## HTTP Status Codes & Error Responses

| Status Code | Meaning |
|---|---|
| `200 OK` | Successful health check or session activity retrieval |
| `201 Created` | Activity event validated and accepted into the current session |
| `409 Conflict` | Duplicate `event_id` already ingested in the current session |
| `422 Unprocessable Entity` | Payload validation failed |
| `500 Internal Server Error` | Unexpected internal error (internal details are not exposed) |

#### Example Duplicate-Event Response (`409 Conflict`)

```json
{
  "error": {
    "code": "DUPLICATE_EVENT",
    "message": "Activity event with event_id 'evt-001' has already been ingested.",
    "details": {
      "event_id": "evt-001"
    }
  }
}
```

#### Example Validation Error Response (`422 Unprocessable Entity`)

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Request payload validation failed.",
    "details": [
      {
        "field": "body.event_id",
        "message": "Value error, event_id must not be empty or whitespace-only.",
        "type": "value_error"
      }
    ]
  }
}
```

## Running Tests

Run the test suite from inside the `backend` directory:

```bash
python -m pytest -v
```
