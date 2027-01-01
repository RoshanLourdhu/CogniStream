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
│   │       ├── activities.py    # POST & GET /api/v1/activities endpoints
│   │       └── analytics.py     # GET /api/v1/analytics/* endpoints
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py              # Environment-backed application settings
│   │   ├── contracts.py           # Cross-component data contract validators
│   │   ├── event_classification.py # Canonical event-type mapping contract
│   │   └── exceptions.py          # Domain exceptions & global error handlers
│   ├── db/
│   │   ├── __init__.py
│   │   └── clickhouse.py        # Lazy ClickHouse connection lifecycle manager
│   ├── models/
│   │   ├── __init__.py
│   │   ├── activity.py          # Pydantic schemas & validation rules
│   │   └── analytics.py         # Analytics API response schemas
│   ├── repositories/
│   │   ├── __init__.py
│   │   └── activity_repository.py  # Persistence abstraction & adapters
│   └── services/
│       ├── __init__.py
│       ├── activity_service.py    # Repository-backed activity & batch service
│       ├── analytics_service.py   # Descriptive & flow/interruption analytics
│       ├── data_quality_service.py # Activity data quality & integrity engine
│       ├── event_normalizer.py    # Adapter from simulator schema to API schema
│       └── simulator_client.py    # HTTP client for Sam's Activity Simulator API
├── tests/
│   ├── integration/
│   │   └── test_clickhouse_repository.py  # Opt-in live ClickHouse tests
│   ├── test_health.py
│   ├── test_activities.py
│   ├── test_analytics_api.py
│   ├── test_analytics_contracts.py
│   ├── test_batch_ingestion.py
│   ├── test_clickhouse_persistence.py
│   ├── test_coding_sessions.py
│   ├── test_context_switching.py
│   ├── test_cross_component_contracts.py
│   ├── test_historical_trends.py
│   ├── test_data_quality.py
│   ├── test_event_classification.py
│   ├── test_repository_persistence.py
│   └── test_simulator_integration.py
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

### Liveness vs. Readiness

- **Liveness (`GET /health`):** Reports whether the FastAPI process is running. It never fails merely because ClickHouse is unavailable.
- **Readiness (`GET /health/ready`):** Reports whether the backend can serve requests using its configured persistence backend (`in_memory` or `clickhouse`).

### `GET /health`
Returns application liveness status, service name, version, environment, and UTC timestamp.

### `GET /health/ready`
Checks persistence readiness without performing database writes or leaking credentials:

- **When `CLICKHOUSE_ENABLED=false` (In-Memory Backend):** Returns HTTP `200` with `database.backend = "in_memory"` and does not attempt a ClickHouse connection.
- **When `CLICKHOUSE_ENABLED=true` and ClickHouse is reachable:** Calls `ClickHouseConnectionManager.ping()` and returns HTTP `200`:

```json
{
  "status": "ready",
  "service": "CogniStream",
  "version": "1.0.0",
  "environment": "development",
  "timestamp": "2026-12-20T06:30:00+00:00",
  "database": {
    "backend": "clickhouse",
    "status": "connected",
    "enabled": true,
    "database": "cognistream",
    "table": "activity_events"
  }
}
```

- **When `CLICKHOUSE_ENABLED=true` and ClickHouse is unavailable:** Returns HTTP `503 Service Unavailable`:

```json
{
  "status": "not_ready",
  "service": "CogniStream",
  "version": "1.0.0",
  "environment": "development",
  "timestamp": "2026-12-20T06:30:00+00:00",
  "database": {
    "backend": "clickhouse",
    "status": "unavailable",
    "enabled": true,
    "detail": "ClickHouse database is unavailable."
  }
}
```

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

### `POST /api/v1/activities/batch`
Validates, normalizes (supporting both API and simulator payloads), deduplicates, and ingests a batch of events, returning a `BatchIngestResponse` observability summary (`batch_id`, `status`: `completed` | `empty` | `partial_success` | `failed`, `total_received`, `accepted`, `duplicates`, `rejected`, `failed`, `processing_time_ms`, and per-item `failures`). Persistence failures never claim events were accepted.

### `GET /health` vs. `GET /health/ready`
- `GET /health`: Pure liveness probe (`200 OK`) independent of database/simulator state.
- `GET /health/ready`: Readiness probe reporting `database` connectivity (`in_memory` or `clickhouse`, returning `503` when ClickHouse is enabled and unreachable) plus `ingestion` visibility (`repository` mode and non-blocking `simulator` configuration status).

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

## Activity Simulator Integration & Event Normalization

> **Future Milestones:** Persistent **ClickHouse** storage and **Apache Airflow** DAG scheduling are planned for upcoming integration phases and are not yet active in this service.

### Why Event Normalization Is Required

Sam's Activity Simulator (`origin/sam`) emits events using `ActivityEvent` (`vscode_activitywatch`, `developer_name`, `duration_sec`, `category`, `is_interruption`, `context_tag`, `metadata`), whereas the FastAPI ingestion API expects `DeveloperActivityEvent` (`vscode`, `application`, `activity_details`). The event normalizer (`app/services/event_normalizer.py`) bridges both schemas without altering existing API contracts or discarding simulator telemetry.

### Data Flow

```text
Sam's Activity Simulator
        |
        v
Simulator Client
        |
        v
Event Normalizer
        |
        v
Pydantic Validation
        |
        v
FastAPI Activity Service
        |
        v
Activity Ingestion API
```

### Schema Mapping Decisions

| Simulator Field (`ActivityEvent`) | Normalized Field (`DeveloperActivityEvent`) | Mapping Rule |
|---|---|---|
| `event_id` | `event_id` | Preserved directly; required non-blank string |
| `developer_id` | `developer_id` | Preserved directly; required non-blank string |
| `source` | `source` | Normalized lowercase; `vscode_activitywatch` maps to `vscode` (`raw_source` preserved) |
| *(derived)* | `application` | Derived consistently (`github` -> `GitHub`, `slack` -> `Slack`, `jira` -> `Jira`, `vscode` -> `VS Code`) |
| `event_type` | `event_type` | Preserved directly; required non-blank string |
| `timestamp` | `timestamp` | Validated as ISO-8601 datetime |
| `metadata` | `activity_details` | Copied into `activity_details` as JSON object |
| `developer_name`, `duration_sec`, `category`, `is_interruption`, `context_tag` | `activity_details.*` | Preserved inside `activity_details` so no telemetry is lost |

### Configuration Requirements

Set optional environment variables in `backend/.env` (see `backend/.env.example`):

- `COGNISTREAM_SIMULATOR_URL` (default: `http://localhost:8001`) — Base URL for Sam's simulator mock API (`GET /events`, `GET /events/{source_name}`).
- `COGNISTREAM_SIMULATOR_TIMEOUT` (default: `5.0`) — HTTP request timeout in seconds for `SimulatorClient`.

## Repository Architecture & ClickHouse Readiness

`ActivityService` delegates all persistence operations to the `ActivityRepository` abstraction in `app/repositories/activity_repository.py`, keeping API routes decoupled from database details.

- **In-Memory Adapter (`InMemoryActivityRepository`, default):** Active when `CLICKHOUSE_ENABLED=false`. Stores events in memory for the current session only (`storage_mode: "in-memory (session-only)"`), supports duplicate `event_id` detection, batch insertion, and filtering by `developer_id`, `source`, and `limit`.
- **ClickHouse Adapter (`ClickHouseActivityRepository`):** Selected when `CLICKHOUSE_ENABLED=true`. Uses `ClickHouseConnectionManager` (`app/db/clickhouse.py`) and maps `DeveloperActivityEvent` records to the `cognistream.activity_events` table schema (`event_id`, `developer_id`, `developer_name`, `timestamp`, `duration_sec`, `source`, `event_type`, `category`, `is_interruption`, `context_tag`, `metadata`).

### ClickHouse Configuration Variables

| Variable | Default | Description |
|---|---|---|
| `CLICKHOUSE_ENABLED` | `false` | Enables ClickHouse repository & connection lifecycle |
| `CLICKHOUSE_HOST` | `localhost` | ClickHouse server hostname |
| `CLICKHOUSE_PORT` | `8123` | ClickHouse HTTP interface port |
| `CLICKHOUSE_DATABASE` | `cognistream` | Target ClickHouse database |
| `CLICKHOUSE_TABLE` | `activity_events` | Target ClickHouse table |
| `CLICKHOUSE_USER` | `default` | ClickHouse username |
| `CLICKHOUSE_PASSWORD` | *(empty)* | ClickHouse password |

### Current Limitations & Future Integration

- **In-Memory Default:** `CLICKHOUSE_ENABLED=false` is the default so local development and unit tests run without a database server. Set `CLICKHOUSE_ENABLED=true` in `backend/.env` to activate `ClickHouseActivityRepository`.
- **ClickHouse Startup & Initialization (Docker Compose):**
  ```bash
  cd backend
  docker compose -f docker-compose.clickhouse.yml up -d
  ```
  `docker-compose.clickhouse.yml` mounts `sql/init_clickhouse.sql` (aligned with Nisha's `analytics/sql/01_create_database.sql` and `02_create_tables.sql`) to initialize `cognistream.activity_events` automatically. To stop:
  ```bash
  docker compose -f docker-compose.clickhouse.yml down
  ```
- **Running Opt-In Live Integration Tests:**
  ```bash
  RUN_CLICKHOUSE_INTEGRATION_TESTS=true python -m pytest tests/integration -v
  ```
  Ordinary `python -m pytest -v` runs skip live ClickHouse tests automatically when `RUN_CLICKHOUSE_INTEGRATION_TESTS` is not `true`.
- **Schema Compatibility & Concurrency Limitations:**
  - `cognistream.activity_events` defines `event_id UUID`; non-UUID `event_id` values are deterministically mapped via UUIDv5 with the original value preserved in `metadata.raw_event_id`.
  - `cognistream.activity_events` does not define a separate `application` column, so `application` is stored inside `metadata.application` and restored on retrieval.
  - Because `MergeTree` does not enforce relational `UNIQUE` constraints, `ClickHouseActivityRepository` performs explicit `exists()` checks before single/batch inserts; this is best-effort and not concurrency-safe under simultaneous writers.
- **Pending Verification:** Live ClickHouse integration has **not** yet been executed in the local Windows environment (Docker Compose and `clickhouse-connect` were unavailable locally; mocked repository tests pass).

## Developer Analytics API (`/api/v1/analytics`)

Analytics endpoints compute real descriptive metrics directly from `ActivityRepository` (`InMemoryActivityRepository` or `ClickHouseActivityRepository`) without fabricating unavailable formulas.

### Endpoints & Query Parameters

| Endpoint | Query Parameters | Description |
|---|---|---|
| `GET /api/v1/analytics/summary` | `developer_id`, `source`, `start_date`, `end_date` | Total events, active developers, source/type/category counts, total duration, observation period |
| `GET /api/v1/analytics/developer/{developer_id}` | `source`, `start_date`, `end_date`, `limit` | Developer-specific distributions, daily aggregates, and chronological timeline (`404` if no events) |
| `GET /api/v1/analytics/focus` | `developer_id`, `start_date`, `end_date` | Deep-work duration (`category == "deep_work"` or `active_coding`/`coding`), average focus session duration, `focus_ratio` |
| `GET /api/v1/analytics/context-switching` | `developer_id`, `start_date`, `end_date` | Observed chronological `source` and `context_tag` transitions per developer and `context_switch_rate` |
| `GET /api/v1/analytics/interruptions` | `developer_id`, `source`, `start_date`, `end_date` | Interruption count, `interruption_percentage` (`count * 100 / total`), duration, source breakdown, daily trend |
| `GET /api/v1/analytics/sessions` | `developer_id`, `start_date`, `end_date`, `limit` | Operationally identified coding sessions, duration stats, developer counts, and daily breakdown |
| `GET /api/v1/analytics/data-quality` | `developer_id`, `source`, `start_date`, `end_date`, `limit` | Structural, temporal, and logical data quality report and heuristic quality score |
| `GET /api/v1/analytics/trends` | `developer_id`, `start_date`, `end_date`, `granularity`, `limit` | Daily or weekly historical activity, focus-session, and context-switching trends plus developer comparisons |

### Response Contract Guarantees

- Every analytics response includes `has_data` (`bool`), `applied_filters` (`developer_id`, `source`, `start_date`, `end_date`), `storage_mode`, and field-level OpenAPI descriptions/constraints (non-negative counts/durations, `focus_ratio` in `[0.0, 1.0]`, `interruption_percentage` in `[0.0, 100.0]`).
- Empty datasets return `200 OK` with `has_data: false` and zeroed aggregates on collection endpoints, and `404 Not Found` on `/api/v1/analytics/developer/{developer_id}`.

### Implemented vs. Planned Metrics & Date Filtering

- **Date Filtering (`start_date`, `end_date`):** Accepted as ISO-8601 timestamps across all `/api/v1/analytics/*` endpoints, normalized to UTC, and pushed down to `ActivityRepository.list_events()`. Inverted ranges (`start_date > end_date`) return `422 Unprocessable Entity` with error code `INVALID_DATE_RANGE`.
- **Deduplication & Duration Safety:** `AnalyticsService` deduplicates events by `event_id` before aggregating and ignores invalid/negative durations or interrupted events during focus calculations.
- **Implemented:** Event counts, durations, distributions, `focus_ratio`, `observed_source_switches`, `observed_context_tag_switches`, `interruption_percentage`, and daily trends.
- **Pending Nisha's Polars Analytics Module:** `focus_fragmentation_index`, `flow_state_stability_estimate`, `task_resumption_latency`, and `unplanned_switching_ratio` (explicitly listed in `pending_metrics` on `/focus` and `/context-switching`).
- **Frontend Integration:** Navya's dashboard (`origin/navya`) currently probes `/health` and uses `Sample Data Mode`; it can now be connected to `/api/v1/analytics/*` once live data is populated.

### Coding Session Analytics (`GET /api/v1/analytics/sessions`)

- **Operational Definition:** A coding session is a chronological sequence of eligible uninterrupted coding events (`category == "deep_work"` or `event_type` in `{"active_coding", "coding"}`, with `is_interruption != true`) for the same developer where inactivity gaps do not exceed `CODING_SESSION_GAP_SECONDS` (default: `300` seconds). Non-coding or interruption events break the current session.
- **Note on Flow-State:** Coding-session identification is an operational activity-based measurement, **not** a direct measurement of psychological flow state or cognitive load.
- **Duration Methodology:** Active intervals `[timestamp, timestamp + duration_sec]` within each session are merged (`merge_active_intervals`) so overlapping durations are not double-counted and idle gaps are excluded from `duration_seconds`. `elapsed_span_seconds` (`session_end - session_start`) is reported separately.
- **Relationship to Nisha's Polars Module:** Implemented independently in `AnalyticsService.get_coding_sessions_analytics()` over `ActivityRepository` (supporting `active_coding` + `deep_work` and interval merging) while `analytics/src/event_processing.py` on `origin/nisha` remains untested.

## Canonical Event Classification Contract (`app/core/event_classification.py`)

To keep Sam's simulator (`origin/sam`), Roshan's FastAPI backend, and Nisha's Polars analytics (`origin/nisha`) aligned without mutating original telemetry:

- **Separation of Concepts:** `source` identifies the platform (`github`, `slack`, `jira`, `vscode`), `event_type` preserves the original action (`active_coding`, `coding`, `pr_review`, etc.), `category` preserves the activity category (`deep_work`, `communication`, etc.), and `is_interruption` preserves the explicit interruption flag (communication events are **not** automatically assumed to be interruptions).
- **Authoritative Alias Mapping (`EVENT_TYPE_ALIAS_MAP`):**
  - `coding`, `active_coding` -> `coding`
  - `communication`, `message`, `slack_message_thread` -> `communication`
  - `interruption` -> `interruption`
  - `idle`, `idle_period` -> `idle`
  - `blocker`, `issue_blocker_flagged` -> `blocker`
  - `pull_request`, `pull_request_opened`, `pr_opened`, `pr_review`, `pr_merged` -> `pull_request`
  - Unknown, empty, or missing `event_type` values -> `other`
- **Original Preservation & Storage Compatibility:** `event_normalizer.py` preserves `event_type` and stores `canonical_event_type` and `original_event_type` in `activity_details` (which serializes into ClickHouse `metadata` JSON without requiring any database schema migration). Historical stored events are classified on the fly.

## Cross-Component Integration Reference (`app/core/contracts.py`)

| Boundary | Status | Contract Notes |
|---|---|---|
| **Sam (`origin/sam`) -> Backend** | **Implemented** | `validate_simulator_event_contract()` validates all 9 simulator event types (`active_coding`, `idle_period`, `git_commit`, `pr_*`, `slack_message_thread`, `issue_*`), normalizes `vscode_activitywatch -> vscode`, preserves `paired_event_id` and metadata, and maps unknown types to `other`. |
| **Backend -> Nisha (`origin/nisha`)** | **Partial** | `cognistream.activity_events` SQL schema and `coding`/`active_coding` canonical classification are aligned. Integration gap: backend `/analytics/context-switching` counts `source`/`context_tag` transitions, whereas Nisha's Polars module counts `category` transitions (`analytics/src/clickhouse_connection.py` remains pending). |
| **Backend -> Navya (`origin/navya`)** | **Implemented** | `validate_analytics_response_contract()` validates all 6 `/api/v1/analytics/*` responses consumed by `frontend/src/utils/analyticsAdapter.js`. Pending metrics (`focus_fragmentation_index`, `flow_state_stability_estimate`, `task_resumption_latency`, `unplanned_switching_ratio`) remain explicitly listed rather than fabricated. |

## Data Quality Monitoring (`GET /api/v1/analytics/data-quality`)

`DataQualityService` (`app/services/data_quality_service.py`) evaluates structural, temporal, and logical integrity without mutating source events:

- **Hard Validation Errors (`severity="error"`):** Missing/blank required fields, invalid timestamps, or unsupported sources (`invalid_events`).
- **Quality Warnings (`severity="warning"`, not rejected):** `naive_timestamp`, `future_timestamp` (beyond 300s tolerance), `unknown_event_type` (canonical `other`), `duplicate_event_id`, `missing_metadata`, `unusual_duration` (> 8 hours), `idle_marked_as_interruption`, and `overlapping_event_sequence`.
- **Quality Score Formula & Limitations:** `max(0, (valid_events / total_events - min(0.5, (warning_events / total_events) * 0.25)) * 100)`, returning `null` when `total_events == 0`. Evaluates structural/logical data quality only — **not** psychological health, burnout, or cognitive state. Repository queries are bounded (`limit=1000`) to avoid unbounded full-table scans.

## Context-Switching Analytics (`GET /api/v1/analytics/context-switching`)

- **Canonical Definition & Eligibility:** Excludes `idle` events (`canonical_event_type == "idle"` or `category == "idle"`) and orders per-developer events deterministically by `(timestamp, event_id)`.
- **Observed Transitions:**
  - `observed_category_switches` (`total_context_switches`): Consecutive per-developer `category` changes (aligned with Nisha's `metric_calculations.md`).
  - `observed_source_switches`: Consecutive per-developer `source` changes (preserved for Navya's `analyticsAdapter.js`).
  - `observed_context_tag_switches`: Consecutive per-developer `context_tag` changes.
- **Rates & Estimated Tax:**
  - `context_switches_per_hour = observed_category_switches / observation_hours` (`0.0` when `observation_hours == 0`).
  - `estimated_switch_tax_seconds = observed_category_switches * CONTEXT_SWITCH_TAX_SECONDS` (default `300` seconds). Explicitly labeled as a **heuristic estimate**, not a measured cognitive recovery duration.
- **Remaining Polars Difference:** Nisha's `calculate_context_switching_metrics()` in `analytics/src/event_processing.py` includes `idle` events in `category` shifts and computes per-developer rows in Polars, whereas the FastAPI endpoint excludes `idle` events and adds `source`/`context_tag` transitions and daily breakdowns.

## Historical Trends Analytics (`GET /api/v1/analytics/trends`)

- **Supported Filters & Granularity:** Accepts `developer_id`, `start_date`, `end_date`, `granularity` (`daily` or `weekly`, ISO Monday UTC bucket start), and `limit` (`1..365`, default `90`).
- **Trend Dimensions:** Each `TrendBucketPoint` reports `date`, `total_events`, `coding_events`, `communication_events`, `interruption_events`, `focus_sessions`, `active_coding_duration_seconds`, `active_coding_duration_minutes`, `average_session_duration_minutes`, `context_switches`, `context_switches_per_hour`, `estimated_switch_tax_seconds`, and `estimated_switch_tax_minutes`. `DeveloperTrendComparison` summarizes per-developer totals across the filtered period, and `focus_session_frequency_change` compares the first and last bucket's `focus_sessions`.
- **UTC & Repository Bounds:** All timestamps are normalized to UTC before bucketing, and `_fetch_filtered_events()` bounds repository reads to `limit=5000` events per request.
- **Measured vs. Heuristic Metrics:** Event counts, focus session counts, and `active_coding_duration_seconds` are measured from stored events, whereas `estimated_switch_tax_seconds` is explicitly a heuristic estimate (`observed_category_switches * CONTEXT_SWITCH_TAX_SECONDS`) and `measured_vs_estimated_note` documents this distinction in every response.
- **Known Limitations:** In-memory session storage only retains events from the current process unless ClickHouse persistence is enabled (`CLICKHOUSE_ENABLED=true`), and historical windows exceeding 5,000 events are capped by the repository read bound.
