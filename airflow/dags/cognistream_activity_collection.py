"""Apache Airflow DAG for periodic developer activity collection in CogniStream."""

from datetime import datetime, timedelta, timezone
import logging
from pathlib import Path
import sys
from typing import Any

from airflow import DAG
from airflow.exceptions import AirflowException
from airflow.operators.python import PythonOperator
import httpx

AIRFLOW_DIR = Path(__file__).resolve().parents[1]
if str(AIRFLOW_DIR) not in sys.path:
    sys.path.insert(0, str(AIRFLOW_DIR))

from config.airflow_config import ensure_backend_on_path, get_pipeline_config

ensure_backend_on_path()

from app.services.event_normalizer import (
    EventNormalizationError,
    normalize_simulator_event,
)
from app.services.simulator_client import SimulatorClient, SimulatorClientError

logger = logging.getLogger(__name__)

DAG_ID = "cognistream_activity_collection"


def check_simulator_availability(
    transport: httpx.BaseTransport | None = None,
    **context: Any,
) -> bool:
    """Verify that Sam's Activity Simulator health endpoint is reachable."""
    config = get_pipeline_config()
    base_url = config.simulator_base_url.rstrip("/")

    try:
        with httpx.Client(
            base_url=base_url,
            timeout=config.simulator_timeout_seconds,
            transport=transport,
        ) as client:
            response = client.get("/health")
            response.raise_for_status()
    except (httpx.RequestError, httpx.HTTPStatusError) as exc:
        logger.error("Simulator availability check failed for %s: %s", base_url, exc)
        raise AirflowException(
            f"Activity simulator is unavailable at {base_url}: {exc}"
        ) from exc

    logger.info("Activity simulator is healthy at %s", base_url)
    return True


def fetch_developer_activity(
    transport: httpx.BaseTransport | None = None,
    **context: Any,
) -> list[dict[str, Any]]:
    """Retrieve simulated developer activity events via SimulatorClient."""
    config = get_pipeline_config()
    sim_client = SimulatorClient(
        base_url=config.simulator_base_url,
        timeout=config.simulator_timeout_seconds,
        transport=transport,
    )

    try:
        events = sim_client.fetch_events(
            days=config.collection_days,
            seed=config.collection_seed,
        )
    except SimulatorClientError as exc:
        logger.error("Failed to fetch developer activity events: %s", exc)
        raise AirflowException(f"Simulator fetch failed: {exc}") from exc

    logger.info("Retrieved %d raw events from simulator", len(events))
    return events


def normalize_activity_events(
    raw_events: list[dict[str, Any]] | None = None,
    **context: Any,
) -> dict[str, Any]:
    """Normalize simulator events using backend event_normalizer."""
    if raw_events is None:
        ti = context.get("ti")
        raw_events = ti.xcom_pull(task_ids="fetch_developer_activity") if ti else []
    raw_events = raw_events or []

    normalized: list[dict[str, Any]] = []
    rejected_errors: list[dict[str, Any]] = []

    for idx, raw_event in enumerate(raw_events):
        try:
            event_model = normalize_simulator_event(raw_event)
            normalized.append(event_model.model_dump(mode="json"))
        except EventNormalizationError as exc:
            event_id = (
                raw_event.get("event_id") if isinstance(raw_event, dict) else None
            )
            logger.warning(
                "Rejected malformed simulator event at index=%d event_id=%s: %s",
                idx,
                event_id,
                exc,
            )
            rejected_errors.append(
                {"index": idx, "event_id": event_id, "error": str(exc)}
            )

    logger.info(
        "Normalized %d events (%d rejected)", len(normalized), len(rejected_errors)
    )
    return {
        "normalized": normalized,
        "rejected_count": len(rejected_errors),
        "rejected_errors": rejected_errors,
    }


def submit_events_to_fastapi(
    normalized_payload: dict[str, Any] | None = None,
    transport: httpx.BaseTransport | None = None,
    **context: Any,
) -> dict[str, Any]:
    """Submit normalized events to FastAPI POST /api/v1/activities."""
    if normalized_payload is None:
        ti = context.get("ti")
        normalized_payload = (
            ti.xcom_pull(task_ids="normalize_activity_events") if ti else {}
        )
    normalized_payload = normalized_payload or {}
    events = normalized_payload.get("normalized", [])
    rejected_count = int(normalized_payload.get("rejected_count", 0))

    config = get_pipeline_config()
    api_base = config.api_base_url.rstrip("/")

    accepted_ids: list[str] = []
    seen_in_run: set[str] = set()
    duplicate_count = 0
    failed_count = 0

    try:
        with httpx.Client(
            base_url=api_base,
            timeout=config.api_timeout_seconds,
            transport=transport,
        ) as client:
            for event in events:
                event_id = event.get("event_id", "")
                if event_id in seen_in_run:
                    duplicate_count += 1
                    continue

                response = client.post("/activities", json=event)

                if response.status_code in (200, 201):
                    seen_in_run.add(event_id)
                    accepted_ids.append(event_id)
                elif response.status_code == 409:
                    seen_in_run.add(event_id)
                    duplicate_count += 1
                    logger.info("Duplicate event skipped (409): event_id=%s", event_id)
                elif response.status_code >= 500:
                    raise AirflowException(
                        f"FastAPI server error ({response.status_code}) while submitting event {event_id}"
                    )
                else:
                    failed_count += 1
                    logger.warning(
                        "FastAPI rejected event_id=%s with HTTP %s",
                        event_id,
                        response.status_code,
                    )
    except httpx.RequestError as exc:
        logger.error("FastAPI connection error at %s: %s", api_base, exc)
        raise AirflowException(
            f"Unable to reach FastAPI ingestion API at {api_base}: {exc}"
        ) from exc

    summary = {
        "accepted_count": len(accepted_ids),
        "duplicate_count": duplicate_count,
        "rejected_count": rejected_count,
        "failed_count": failed_count,
        "accepted_event_ids": accepted_ids,
    }
    logger.info(
        "FastAPI submission complete: accepted=%d duplicate=%d failed=%d",
        summary["accepted_count"],
        summary["duplicate_count"],
        summary["failed_count"],
    )
    return summary


def report_ingestion_summary(
    submission_summary: dict[str, Any] | None = None,
    **context: Any,
) -> dict[str, Any]:
    """Log and return the final ingestion run summary."""
    if submission_summary is None:
        ti = context.get("ti")
        submission_summary = (
            ti.xcom_pull(task_ids="submit_events_to_fastapi") if ti else {}
        )
    submission_summary = submission_summary or {}

    accepted_count = int(submission_summary.get("accepted_count", 0))
    duplicate_count = int(submission_summary.get("duplicate_count", 0))
    rejected_count = int(submission_summary.get("rejected_count", 0))
    failed_count = int(submission_summary.get("failed_count", 0))
    total_processed = accepted_count + duplicate_count + rejected_count + failed_count

    if total_processed == 0:
        ingestion_status = "empty"
    elif rejected_count == 0 and failed_count == 0:
        ingestion_status = "success"
    elif accepted_count > 0 or duplicate_count > 0:
        ingestion_status = "partial_success"
    else:
        ingestion_status = "failed"

    report = {
        "dag_id": DAG_ID,
        "ingestion_status": ingestion_status,
        "reported_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_processed": total_processed,
        "accepted_count": accepted_count,
        "duplicate_count": duplicate_count,
        "rejected_count": rejected_count,
        "failed_count": failed_count,
    }
    logger.info("CogniStream ingestion summary: %s", report)
    return report


_config = get_pipeline_config()

default_args = {
    "owner": "roshan",
    "depends_on_past": False,
    "retries": _config.retries,
    "retry_delay": timedelta(minutes=_config.retry_delay_minutes),
}

with DAG(
    dag_id=DAG_ID,
    description="Collect simulated developer activity events, normalize them, and submit to CogniStream FastAPI.",
    default_args=default_args,
    start_date=datetime(2026, 12, 17, tzinfo=timezone.utc),
    schedule_interval=_config.schedule_interval,
    catchup=False,
    tags=["cognistream", "ingestion", "simulator"],
) as dag:
    check_simulator_task = PythonOperator(
        task_id="check_simulator_availability",
        python_callable=check_simulator_availability,
    )

    fetch_activity_task = PythonOperator(
        task_id="fetch_developer_activity",
        python_callable=fetch_developer_activity,
    )

    normalize_events_task = PythonOperator(
        task_id="normalize_activity_events",
        python_callable=normalize_activity_events,
    )

    submit_events_task = PythonOperator(
        task_id="submit_events_to_fastapi",
        python_callable=submit_events_to_fastapi,
    )

    report_summary_task = PythonOperator(
        task_id="report_ingestion_summary",
        python_callable=report_ingestion_summary,
    )

    (
        check_simulator_task
        >> fetch_activity_task
        >> normalize_events_task
        >> submit_events_task
        >> report_summary_task
    )
