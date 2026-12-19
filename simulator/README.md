# CogniStream Activity Simulator

Generates deterministic, validated JSON developer activity events across **VS Code ActivityWatch**, **GitHub**, **Slack**, and **Jira** for downstream Airflow ingestion and ClickHouse/Polars analytics.

> **Scientific note:** Simulated events represent observable software workflow activity only. They do not claim to measure neurological cognitive load, mental health, or burnout.

## Event Data Dictionary (`ActivityEvent`)

Implemented in `simulator/schema.py` and validated by `simulator/validate_data.py`.

| Field | Type | Mandatory | Example | Validation Rules & Source |
| :--- | :--- | :--- | :--- | :--- |
| `event_id` | string (UUIDv4) | Yes | `"550e8400-e29b-41d4-a716-446655440000"` | Non-empty, unique per dataset; deterministic per `seed` via `next_event_id(rng)` |
| `developer_id` | string | Yes | `"DEV-01"` | Non-empty string (`DEV-01` to `DEV-04` in current simulator) |
| `developer_name` | string | Yes | `"Arjun Mehta"` | Non-empty string |
| `timestamp` | string (ISO-8601 UTC) | Yes | `"2026-12-14T09:01:00Z"` | Must end with `Z` and parse as valid UTC datetime; sorted chronologically |
| `duration_sec` | int | Yes | `1800` | Integer `>= 0` (booleans rejected) |
| `source` | string | Yes | `"vscode_activitywatch"` | One of `vscode_activitywatch`, `github`, `slack`, `jira` |
| `event_type` | string | Yes | `"active_coding"` | Non-empty string; see emitted types below |
| `category` | string | Yes | `"deep_work"` | One of `deep_work`, `code_review`, `communication`, `task_management`, `idle` |
| `is_interruption` | bool | Yes | `false` | Strict boolean (`true` / `false`) |
| `context_tag` | string | Yes | `"CS-101"` | Non-empty ticket key, PR ID, or Slack channel |
| `metadata` | object (JSON) | Yes | `{"file_name": "api_routes.py", "language": "python"}` | Must be a JSON object (`dict`); source-specific fields |

### Currently Emitted Event Types & Metadata

| Source | `event_type` | `category` | `is_interruption` | `metadata` keys |
| :--- | :--- | :--- | :--- | :--- |
| `vscode_activitywatch` | `active_coding` | `deep_work` | `false` | `file_name`, `language`, `keystrokes`, `lines_modified` |
| `github` | `git_commit` | `deep_work` | `false` | `repo`, `branch`, `files_changed` |
| `github` | `pr_review` | `code_review` | `true` | `repo`, `comments_left`, `approved` |
| `slack` | `slack_message_thread` | `communication` | `true` | `channel`, `is_dm`, `messages_sent` |
| `jira` | `issue_status_update` | `task_management` | `true` | `ticket_key`, `transition`, `context_switched` |

## Mock API Endpoints (for Airflow)

Start locally from the repository root (`CogniStream\CogniStream`):

~~~bash
uvicorn simulator.mock_api:app --reload --port 8001
~~~

All `GET` endpoints are read-only (in-memory via `build_dataset()`) and return deterministic `event_id` values for the same `seed`.

| Method & Path | Query Params | Response | Errors |
| :--- | :--- | :--- | :--- |
| `GET /health` | None | `{"status": "ok", "service": "cognistream-activity-simulator"}` | — |
| `GET /events` | `days` (`1–30`, default `1`), `seed` (default `42`), optional `source` | `{"count": <int>, "events": [...]}` | `400` invalid `source`, `422` invalid `days` |
| `GET /events/{source_name}` | `days` (`1–30`, default `1`), `seed` (default `42`) | `{"source": "<normalized>", "count": <int>, "events": [...]}` | `404` unknown source (`vscode` aliases `vscode_activitywatch`) |

## Local Commands

~~~bash
# Generate 5 days of reproducible sample data
python simulator/activity_simulator.py --days 5 --seed 42 --output simulator/data/sample_events.json

# Validate schema, unique IDs, UTC timestamps, and source breakdown
python simulator/validate_data.py simulator/data/sample_events.json

# Run simulator and Mock API tests
python -m unittest discover -s simulator/tests -v
~~~

## Current Limitations & Pending Integration

- **Contract alignment pending:** Field names, `category` values, and response envelopes must be verified against Roshan's simulator client and normalizer on `origin/roshan` before modifying `schema.py`.
- **Event coverage:** Only 5 event types are currently simulated; `idle` is allowed by `VALID_CATEGORIES` but not yet emitted. Mid-session interruptions, PR/review lifecycle pairs, Jira blocker events, and planned vs. unplanned switch flags are planned after schema alignment.
- **CI workflow pending:** Automated GitHub Actions workflow for tests and validation has not yet been added.
