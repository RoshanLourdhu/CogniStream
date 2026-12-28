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
| `github` | `pr_review` | `code_review` | `true` | `repo`, `pull_request_number`, `comments_left`, `approved` |
| `github` | `pr_opened` | `code_review` | `true` | `repo`, `pull_request_number` |
| `github` | `pr_merged` | `code_review` | `true` | `repo`, `pull_request_number` |
| `slack` | `slack_message_thread` | `communication` | `true` | `channel`, `is_dm`, `messages_sent` |
| `jira` | `issue_status_update` | `task_management` | `true` | `ticket_key`, `transition`, `context_switched` |
| `jira` | `issue_blocker_flagged` | `task_management` | `true` | `ticket_key`, `context_switched`, `blocker_reason` |
| `vscode_activitywatch` | `idle_period` | `idle` | `false` | `paired_event_id` |

### Week 2 Sample Dataset

The checked-in `simulator/data/sample_events.json` contains 618 events:

| `event_type` | Count |
| :--- | ---: |
| `idle_period` | 184 (~29.8%) |
| `active_coding` | 163 |
| `slack_message_thread` | 92 |
| `git_commit` | 87 |
| `pr_review` | 35 |
| `issue_status_update` | 31 |
| `issue_blocker_flagged` | 16 |
| `pr_opened` | 5 |
| `pr_merged` | 5 |

Each interruption has exactly one paired `idle_period`, and the two events refer to each other through `metadata.paired_event_id`. This gives 184 idle events: one for each of the 184 interruptions (92 Slack threads + 35 PR reviews + 31 Jira status updates + 16 Jira blocker flags + 5 PR openings + 5 PR merges). The `pr_opened` and `pr_merged` counts are balanced at 5 each.

The Week 2 additions do not change the 11-field top-level event schema, the allowed `source` values (`vscode_activitywatch`, `github`, `slack`, `jira`), the non-negative integer `duration_sec` contract, deterministic `event_id` generation for a fixed seed, or Jira's `metadata.context_switched` field. Regression tests in `simulator/tests/test_mock_api.py` cover `GET /events?source=` alias/normalization behavior for `vscode` (including whitespace and case normalization), `github`, empty strings, and invalid values.

### Week 2 Dataset Integrity Checks

`simulator/validate_data.py` checks that each `idle_period` has a non-empty `metadata.paired_event_id` identifying an existing non-idle event, and that the linked event points back to the idle event. A non-idle event with `paired_event_id` must likewise identify an idle event and link back. These reciprocal links make generated interruption/idle pairs symmetric and one-to-one; the validator does not separately require the paired event's `is_interruption` flag to be `true`, nor require every interruption to carry a pair ID.

By default, the validator allows in-flight PRs and requires `pr_merged` to be less than or equal to `pr_opened`; it fails with both counts if there are more merges than openings. Pass `--strict-pr-balance` to require equal dataset-wide `pr_opened` and `pr_merged` counts. For Jira event types `issue_status_update` and `issue_blocker_flagged`, it requires `metadata.context_switched` to be a boolean. When `context_switched` is `true`, `metadata.context_switch_type` must be `"planned"` (`issue_status_update`) or `"unplanned"` (`issue_blocker_flagged`); when `false`, it must be omitted or null.

## Mock API Endpoints (for Airflow)

Start locally from the repository root (`CogniStream\CogniStream`):

~~~bash
uvicorn simulator.mock_api:app --reload --port 8001
~~~

All `GET` endpoints are read-only (in-memory via `build_dataset()`) and return deterministic `event_id` values for the same `seed`.

| Method & Path | Query Params | Response | Errors |
| :--- | :--- | :--- | :--- |
| `GET /health` | None | `{"status": "ok", "service": "cognistream-activity-simulator"}` | - |
| `GET /events` | `days` (`1-30`, default `1`), `seed` (default `42`), optional `source` | `{"count": <int>, "events": [...]}` | `400` invalid `source`, `422` invalid `days` |
| `GET /events/{source_name}` | `days` (`1-30`, default `1`), `seed` (default `42`) | `{"source": "<normalized>", "count": <int>, "events": [...]}` | `404` unknown source (`vscode` aliases `vscode_activitywatch`) |

### Live Smoke Test (PowerShell)

With `uvicorn` running on port `8001`, run this in a second terminal:

~~~powershell
Invoke-RestMethod "http://127.0.0.1:8001/health"
$a = Invoke-RestMethod "http://127.0.0.1:8001/events?days=1&seed=42"
$b = Invoke-RestMethod "http://127.0.0.1:8001/events?days=1&seed=42"
"count=$($a.count) same_ids=$(($a.events.event_id -join ',') -eq ($b.events.event_id -join ','))"
$v = Invoke-RestMethod "http://127.0.0.1:8001/events/vscode?days=1&seed=42"
"vscode_source=$($v.source) count=$($v.count)"
~~~

Expected output: `status = ok`, `same_ids=True`, and `vscode_source=vscode_activitywatch`.

## Local Setup & Commands

Install runtime dependencies plus `httpx` (required by FastAPI's `TestClient` in `simulator/tests/test_mock_api.py`):

~~~bash
python -m pip install -r simulator/requirements.txt httpx
~~~

~~~bash
# Generate 5 days of reproducible sample data
python simulator/activity_simulator.py --days 5 --seed 42 --output simulator/data/sample_events.json

# Validate schema, unique IDs, UTC timestamps, and source breakdown
python simulator/validate_data.py simulator/data/sample_events.json

# Run simulator and Mock API unit tests
python -m unittest discover -s simulator/tests -v
~~~

The suite contains 18 unit tests: 13 in `test_simulator.py` and 5 in `test_mock_api.py`. Week 2 validator tests cover missing, nonexistent, idle-target, and asymmetric pair IDs; default and strict PR balance rules; and missing or non-boolean Jira `context_switched` values. The generated-data validation test uses `days=2, seed=9`; the default PR balance test also verifies that `days=2, seed=99` validates despite an in-flight PR.

## Continuous Integration

GitHub Actions workflow `.github/workflows/simulator-ci.yml` runs automatically on pushes to `sam` or `main` (and pull requests targeting `main`) that touch `simulator/**` or the workflow file itself. It installs `simulator/requirements.txt` and `httpx` on Python 3.13, runs the unit test suite, and validates `simulator/data/sample_events.json`.

## Current Limitations & Pending Integration

- **Backend compatibility:** The latest verified `origin/roshan` commit is `8658880`, still separate until merged by its owner. Earlier commits on that branch include `ecd268c`, whose `EVENT_TYPE_ALIAS_MAP` maps `active_coding` to `coding`, `idle_period` to `idle`, `issue_blocker_flagged` to `blocker`, and `pr_opened`/`pr_review`/`pr_merged` to `pull_request`; `b567719` uses `LowCardinality(String)` for ClickHouse `source`, `event_type`, and `category`. `09d5222` standardizes analytics API response contracts across routes, models, and services, with contract tests; the changed API models retain original `event_type` values. The latest verified `origin/navya` commit is `235f6a8`, also still separate until merged by its owner; it adds settings and integrations pages, app routing, and settings storage. The latest verified `origin/nisha` commit is `b009e41`; its commits add analytics metric validation and documentation, with no `simulator/` changes or explicit event-type allowlist. Its analytics processing does compare literal `coding` and `message` values, however, so `active_coding` is not recognized as coding by those routines unless normalized first. Week 2 simulator updates through `0d8b0d5` are merged into `main` at `b031c8d`.
- **Event coverage:** The simulator emits the nine event types listed above, including idle periods, Jira blocker flags, and PR lifecycle events. Planned vs. unplanned context-switch flags (`metadata.context_switch_type`) are emitted on Jira events when `context_switched` is `true` and validated by `simulator/validate_data.py`.
- **CI run verification:** Confirm the latest workflow run status in the repository's GitHub **Actions** tab after each push.
