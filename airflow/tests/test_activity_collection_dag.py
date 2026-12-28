"""Unit tests for the CogniStream Airflow activity collection DAG."""

import importlib
import importlib.util
from pathlib import Path
import sys
import types

import httpx
import pytest


def _ensure_airflow_module_for_tests() -> None:
    """Provide a lightweight Airflow stub only when apache-airflow is not installed."""
    try:
        import airflow  # noqa: F401
        from airflow.exceptions import AirflowException as _AE  # noqa: F401
        from airflow.operators.python import PythonOperator as _PO  # noqa: F401
        return
    except (ImportError, AttributeError):
        pass

    airflow_mod = types.ModuleType("airflow")
    airflow_mod.__path__ = [str(Path(__file__).resolve().parents[1])]
    exceptions_mod = types.ModuleType("airflow.exceptions")
    operators_mod = types.ModuleType("airflow.operators")
    python_op_mod = types.ModuleType("airflow.operators.python")

    class AirflowException(Exception):
        pass

    class _StubTask:
        def __init__(self, task_id: str, python_callable=None, **_kwargs) -> None:
            self.task_id = task_id
            self.python_callable = python_callable
            self.upstream_task_ids: set[str] = set()
            self.downstream_task_ids: set[str] = set()

        def __rshift__(self, other: "_StubTask") -> "_StubTask":
            self.downstream_task_ids.add(other.task_id)
            other.upstream_task_ids.add(self.task_id)
            return other

    class _StubDAG:
        def __init__(
            self,
            dag_id: str,
            description: str = "",
            default_args: dict | None = None,
            start_date=None,
            schedule_interval=None,
            catchup: bool = True,
            tags: list[str] | None = None,
        ) -> None:
            self.dag_id = dag_id
            self.description = description
            self.default_args = default_args or {}
            self.start_date = start_date
            self.schedule_interval = schedule_interval
            self.catchup = catchup
            self.tags = tags or []
            self.tasks: list[_StubTask] = []

        def __enter__(self) -> "_StubDAG":
            _StubDAG._active = self
            return self

        def __exit__(self, *_args) -> None:
            _StubDAG._active = None

        @property
        def task_dict(self) -> dict[str, _StubTask]:
            return {t.task_id: t for t in self.tasks}

    _StubDAG._active = None

    def _python_operator(task_id: str, python_callable=None, **kwargs) -> _StubTask:
        task = _StubTask(task_id=task_id, python_callable=python_callable, **kwargs)
        if _StubDAG._active is not None:
            _StubDAG._active.tasks.append(task)
        return task

    airflow_mod.DAG = _StubDAG
    exceptions_mod.AirflowException = AirflowException
    python_op_mod.PythonOperator = _python_operator

    sys.modules["airflow"] = airflow_mod
    sys.modules["airflow.exceptions"] = exceptions_mod
    sys.modules["airflow.operators"] = operators_mod
    sys.modules["airflow.operators.python"] = python_op_mod


_ensure_airflow_module_for_tests()

AIRFLOW_DIR = Path(__file__).resolve().parents[1]
if str(AIRFLOW_DIR) not in sys.path:
    sys.path.insert(0, str(AIRFLOW_DIR))

from airflow.exceptions import AirflowException  # noqa: E402

dag_module = importlib.import_module("dags.cognistream_activity_collection")


def _sample_simulator_events() -> list[dict[str, object]]:
    return [
        {
            "event_id": "evt-sim-001",
            "developer_id": "DEV-01",
            "developer_name": "Arjun Mehta",
            "timestamp": "2026-12-17T09:00:00Z",
            "duration_sec": 300,
            "source": "github",
            "event_type": "pr_review",
            "category": "code_review",
            "is_interruption": True,
            "context_tag": "PR-51",
            "metadata": {"repo": "RoshanLourdhu/CogniStream"},
        },
        {
            "event_id": "evt-sim-002",
            "developer_id": "DEV-03",
            "developer_name": "Karthik Rao",
            "timestamp": "2026-12-17T09:10:00Z",
            "duration_sec": 1200,
            "source": "vscode_activitywatch",
            "event_type": "active_coding",
            "category": "deep_work",
            "is_interruption": False,
            "context_tag": "CS-105",
            "metadata": {"file_name": "dag.py", "keystrokes": 420},
        },
    ]


def test_dag_import_and_definition() -> None:
    """DAG should import cleanly with expected ID, schedule, catchup, and UTC start_date."""
    dag = dag_module.dag
    assert dag.dag_id == "cognistream_activity_collection"
    assert dag.catchup is False
    assert dag.start_date.tzinfo is not None
    assert dag.default_args["retries"] >= 1
    assert set(dag.task_dict.keys()) == {
        "check_simulator_availability",
        "fetch_developer_activity",
        "normalize_activity_events",
        "submit_events_to_fastapi",
        "report_ingestion_summary",
    }


def test_dag_task_dependency_ordering() -> None:
    """Tasks should execute sequentially from availability check to summary report."""
    tasks = dag_module.dag.task_dict
    assert "fetch_developer_activity" in tasks["check_simulator_availability"].downstream_task_ids
    assert "normalize_activity_events" in tasks["fetch_developer_activity"].downstream_task_ids
    assert "submit_events_to_fastapi" in tasks["normalize_activity_events"].downstream_task_ids
    assert "report_ingestion_summary" in tasks["submit_events_to_fastapi"].downstream_task_ids


def test_check_simulator_availability_success_and_failure() -> None:
    """Availability check should succeed on 200 and raise AirflowException on failure."""
    ok_transport = httpx.MockTransport(
        lambda _req: httpx.Response(200, json={"status": "ok"})
    )
    assert dag_module.check_simulator_availability(transport=ok_transport) is True

    def fail_handler(_req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused")

    with pytest.raises(AirflowException, match="unavailable"):
        dag_module.check_simulator_availability(
            transport=httpx.MockTransport(fail_handler)
        )


def test_fetch_developer_activity_success_and_empty() -> None:
    """Fetch task should return events on 200 and handle empty event lists."""
    events = _sample_simulator_events()
    ok_transport = httpx.MockTransport(
        lambda _req: httpx.Response(200, json={"count": len(events), "events": events})
    )
    fetched = dag_module.fetch_developer_activity(transport=ok_transport)
    assert len(fetched) == 2

    empty_transport = httpx.MockTransport(
        lambda _req: httpx.Response(200, json={"count": 0, "events": []})
    )
    assert dag_module.fetch_developer_activity(transport=empty_transport) == []


def test_fetch_developer_activity_invalid_response_raises_retryable_error() -> None:
    """Invalid simulator responses should raise AirflowException for task retry."""
    bad_transport = httpx.MockTransport(
        lambda _req: httpx.Response(500, json={"detail": "Internal error"})
    )
    with pytest.raises(AirflowException, match="Simulator fetch failed"):
        dag_module.fetch_developer_activity(transport=bad_transport)


def test_normalize_activity_events_valid_and_malformed() -> None:
    """Normalization should convert valid events and log/count rejected malformed events."""
    raw = _sample_simulator_events() + [
        {"event_id": "", "developer_id": "DEV-01", "source": "github"}
    ]
    result = dag_module.normalize_activity_events(raw_events=raw)

    assert len(result["normalized"]) == 2
    assert result["rejected_count"] == 1
    assert result["normalized"][1]["source"] == "vscode"
    assert result["normalized"][1]["application"] == "VS Code"
    assert result["normalized"][1]["activity_details"]["raw_source"] == "vscode_activitywatch"


def test_submit_events_to_fastapi_handles_201_409_and_intra_batch_duplicates() -> None:
    """Submission should count 201 accepted, 409 conflicts, and skip duplicate IDs in batch."""
    normalized_payload = dag_module.normalize_activity_events(
        raw_events=_sample_simulator_events() + [_sample_simulator_events()[0]]
    )

    def api_handler(request: httpx.Request) -> httpx.Response:
        if b"evt-sim-002" in request.content:
            return httpx.Response(409, json={"error": {"code": "DUPLICATE_EVENT"}})
        return httpx.Response(201, json={"status": "accepted"})

    summary = dag_module.submit_events_to_fastapi(
        normalized_payload=normalized_payload,
        transport=httpx.MockTransport(api_handler),
    )

    assert summary["accepted_count"] == 1
    assert summary["duplicate_count"] == 2
    assert summary["failed_count"] == 0
    assert summary["accepted_event_ids"] == ["evt-sim-001"]


def test_submit_events_to_fastapi_connection_and_server_failures() -> None:
    """FastAPI connection failures and 5xx errors should raise retryable AirflowException."""
    normalized_payload = dag_module.normalize_activity_events(
        raw_events=_sample_simulator_events()
    )

    def conn_error(_req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("API down")

    with pytest.raises(AirflowException, match="Unable to reach FastAPI"):
        dag_module.submit_events_to_fastapi(
            normalized_payload=normalized_payload,
            transport=httpx.MockTransport(conn_error),
        )

    server_err_transport = httpx.MockTransport(
        lambda _req: httpx.Response(503, json={"detail": "Service unavailable"})
    )
    with pytest.raises(AirflowException, match="FastAPI server error"):
        dag_module.submit_events_to_fastapi(
            normalized_payload=normalized_payload,
            transport=server_err_transport,
        )


def test_report_ingestion_summary_from_xcom() -> None:
    """Summary task should pull submission counts from XCom and format report."""

    class _FakeTI:
        def xcom_pull(self, task_ids: str):
            assert task_ids == "submit_events_to_fastapi"
            return {
                "accepted_count": 4,
                "duplicate_count": 1,
                "rejected_count": 2,
                "failed_count": 0,
            }

    report = dag_module.report_ingestion_summary(ti=_FakeTI())
    assert report["dag_id"] == "cognistream_activity_collection"
    assert report["accepted_count"] == 4
    assert report["duplicate_count"] == 1
    assert report["rejected_count"] == 2
    assert report["failed_count"] == 0


@pytest.mark.parametrize(
    ("summary_input", "expected_status"),
    [
        ({"accepted_count": 3, "duplicate_count": 0, "rejected_count": 0, "failed_count": 0}, "success"),
        ({"accepted_count": 0, "duplicate_count": 0, "rejected_count": 0, "failed_count": 0}, "empty"),
        ({"accepted_count": 2, "duplicate_count": 0, "rejected_count": 1, "failed_count": 0}, "partial_success"),
        ({"accepted_count": 0, "duplicate_count": 0, "rejected_count": 2, "failed_count": 1}, "failed"),
    ],
)
def test_report_ingestion_summary_distinguishes_run_outcomes(
    summary_input: dict[str, int],
    expected_status: str,
) -> None:
    """Summary task should classify runs as success, empty, partial_success, or failed."""
    report = dag_module.report_ingestion_summary(submission_summary=summary_input)
    assert report["ingestion_status"] == expected_status
