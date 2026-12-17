# CogniStream Apache Airflow Orchestration

Apache Airflow DAGs and configuration for periodically collecting simulated developer activity events, normalizing them, and submitting them to the CogniStream FastAPI ingestion API.

> **Storage & Future Milestones:** FastAPI currently stores ingested events in memory for the running session only (`in-memory (session-only)`). Persistent **ClickHouse** storage and analytics aggregation are planned for upcoming milestones.

## Architecture

```text
Sam's Activity Simulator
          |
          v
Apache Airflow DAG
          |
          v
Simulator Client
          |
          v
Event Normalizer
          |
          v
FastAPI Activity API
          |
          v
Activity Ingestion Service
```

## Directory Structure

```text
airflow/
├── config/
│   ├── __init__.py
│   └── airflow_config.py               # Environment-backed pipeline config
├── dags/
│   ├── __init__.py
│   └── cognistream_activity_collection.py  # Main ingestion DAG
├── tests/
│   └── test_activity_collection_dag.py     # Unit tests (mocked HTTP)
├── README.md
└── requirements-airflow.txt
```

## DAG Workflow (`cognistream_activity_collection`)

Schedule default: `*/15 * * * *` (UTC, `catchup=False`, `retries=2`, `retry_delay=5m`).

1. **`check_simulator_availability`**: Probes `GET {SIMULATOR_BASE_URL}/health`. Fails with a retryable `AirflowException` if unreachable.
2. **`fetch_developer_activity`**: Reuses `SimulatorClient` (`backend/app/services/simulator_client.py`) to fetch events via `GET /events`.
3. **`normalize_activity_events`**: Reuses `normalize_simulator_event` (`backend/app/services/event_normalizer.py`) to map simulator events (`vscode_activitywatch` -> `vscode`, `metadata` -> `activity_details`) and logs/counts any malformed records.
4. **`submit_events_to_fastapi`**: Submits normalized events to `POST {COGNISTREAM_API_BASE_URL}/activities`, handling `201 Created` and `409 Conflict` (duplicate `event_id`) gracefully while raising retryable errors on `5xx` or connection failures.
5. **`report_ingestion_summary`**: Logs and returns accepted, duplicate, rejected, and failed counts.

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `SIMULATOR_BASE_URL` | `http://localhost:8001` | Base URL for Sam's Activity Simulator |
| `SIMULATOR_TIMEOUT_SECONDS` | `5.0` | Timeout in seconds for simulator requests |
| `COGNISTREAM_API_BASE_URL` | `http://localhost:8000/api/v1` | Base URL for CogniStream FastAPI backend |
| `COGNISTREAM_API_TIMEOUT_SECONDS` | `5.0` | Timeout in seconds for FastAPI requests |
| `COGNISTREAM_DAG_SCHEDULE` | `*/15 * * * *` | Cron schedule interval for the DAG |
| `COGNISTREAM_COLLECTION_DAYS` | `1` | `days` query parameter passed to `/events` |
| `COGNISTREAM_COLLECTION_SEED` | `42` | `seed` query parameter passed to `/events` |

## Setup & Execution (Linux / WSL2 / Docker)

> **Note:** Apache Airflow targets Linux/macOS/WSL2/Docker. Keep Airflow dependencies in a dedicated virtual environment separate from `backend/requirements.txt`.

1. Create a virtual environment and install Airflow dependencies:

   ```bash
   python -m venv .venv-airflow
   source .venv-airflow/bin/activate
   pip install -r airflow/requirements-airflow.txt
   ```

2. Point Airflow to this repository's DAG folder and initialize metadata DB:

   ```bash
   export AIRFLOW__CORE__DAGS_FOLDER="$(pwd)/airflow/dags"
   export AIRFLOW__CORE__LOAD_EXAMPLES="False"
   airflow db migrate
   ```

3. Start Airflow standalone (scheduler + webserver):

   ```bash
   airflow standalone
   ```

4. Trigger the DAG manually and inspect logs:

   ```bash
   airflow dags trigger cognistream_activity_collection
   airflow dags list-runs -d cognistream_activity_collection
   ```

   Task logs are available in the Airflow Web UI (`http://localhost:8080`) or under `$AIRFLOW_HOME/logs/dag_id=cognistream_activity_collection/`.

## Running Unit Tests

Unit tests use `httpx.MockTransport` (no live simulator, FastAPI server, or Airflow scheduler required):

```bash
python -m pytest airflow/tests -v
```

## Known Limitations

- `ActivityService` in FastAPI currently uses in-memory session storage; events are not persisted across backend restarts until ClickHouse integration is completed.
- On Windows without WSL2/Docker, `apache-airflow` cannot run natively; the unit test suite provides a lightweight test stub when `airflow` is not installed so DAG structure and task logic can still be verified locally.
