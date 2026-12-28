"""Tests for batch ingestion observability, failure handling, and ingestion readiness."""

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings
from app.db.clickhouse import ClickHouseConnectionManager, DatabaseConnectionError
from app.main import app
from app.repositories.activity_repository import ClickHouseActivityRepository
from app.services.activity_service import ActivityService, activity_service

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_store() -> None:
    """Ensure clean repository state before and after each test."""
    activity_service.clear()
    yield
    activity_service.clear()


def _valid_api_event(event_id: str = "evt-b1") -> dict[str, object]:
    return {
        "event_id": event_id,
        "developer_id": "DEV-01",
        "source": "github",
        "event_type": "pr_opened",
        "timestamp": "2026-12-28T09:00:00Z",
        "application": "GitHub",
        "activity_details": {"duration_sec": 120},
    }


def _valid_simulator_event(event_id: str = "evt-sim-b2") -> dict[str, object]:
    return {
        "event_id": event_id,
        "developer_id": "DEV-02",
        "developer_name": "Priya Nair",
        "timestamp": "2026-12-28T09:10:00Z",
        "duration_sec": 600,
        "source": "vscode_activitywatch",
        "event_type": "active_coding",
        "category": "deep_work",
        "is_interruption": False,
        "context_tag": "CS-201",
        "metadata": {"file_name": "batch.py"},
    }


def test_batch_ingestion_completed_and_empty() -> None:
    """POST /api/v1/activities/batch should report completed and empty statuses accurately."""
    empty_resp = client.post("/api/v1/activities/batch", json={"events": []})
    assert empty_resp.status_code == 200
    empty_body = empty_resp.json()
    assert empty_body["status"] == "empty"
    assert empty_body["total_received"] == 0
    assert empty_body["accepted"] == 0
    assert empty_body["processing_time_ms"] >= 0.0

    resp = client.post(
        "/api/v1/activities/batch",
        json={"events": [_valid_api_event("evt-1"), _valid_simulator_event("evt-2")]},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "completed"
    assert body["total_received"] == 2
    assert body["accepted"] == 2
    assert body["duplicates"] == 0
    assert body["rejected"] == 0
    assert body["failed"] == 0
    assert body["accepted_event_ids"] == ["evt-1", "evt-2"]
    assert client.get("/api/v1/activities").json()["count"] == 2


def test_batch_ingestion_handles_duplicates_and_mixed_invalid_events() -> None:
    """Batch should isolate invalid events and duplicates without failing valid events."""
    assert client.post("/api/v1/activities", json=_valid_api_event("evt-existing")).status_code == 201

    payload = {
        "events": [
            _valid_api_event("evt-existing"),  # duplicate in repo
            _valid_api_event("evt-new-1"),
            _valid_api_event("evt-new-1"),  # duplicate in batch
            {"event_id": "", "developer_id": "DEV-01", "source": "github"},  # missing/blank
            {**_valid_api_event("evt-bad-src"), "source": "bitbucket"},  # unsupported source
            {**_valid_api_event("evt-bad-ts"), "timestamp": "not-a-timestamp"},  # bad timestamp
        ]
    }
    resp = client.post("/api/v1/activities/batch", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "partial_success"
    assert body["total_received"] == 6
    assert body["accepted"] == 1
    assert body["duplicates"] == 2
    assert body["rejected"] == 3
    assert body["failed"] == 0
    assert body["accepted_event_ids"] == ["evt-new-1"]
    assert body["duplicate_event_ids"] == ["evt-existing", "evt-new-1"]
    assert all(item["category"] == "rejected" for item in body["failures"])


def test_batch_ingestion_repository_failure_does_not_claim_persistence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Repository write failures should mark events failed and accepted=0."""

    def _fail_insert(_events: object) -> list[object]:
        raise DatabaseConnectionError("secret-host-credential-leak")

    monkeypatch.setattr(activity_service.repository, "insert_batch", _fail_insert)

    resp = client.post(
        "/api/v1/activities/batch",
        json={"events": [_valid_api_event("evt-fail-1")]},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "failed"
    assert body["accepted"] == 0
    assert body["failed"] == 1
    assert body["accepted_event_ids"] == []
    assert "secret-host-credential-leak" not in str(body)


def test_batch_ingestion_works_with_mocked_clickhouse_repository() -> None:
    """ActivityService.ingest_activity_batch should work over ClickHouseActivityRepository."""

    class _QueryResult:
        def __init__(self, rows: list[object]) -> None:
            self.result_rows = rows

    class _FakeCHClient:
        def __init__(self) -> None:
            self.rows: list[dict[str, object]] = []

        def query(self, query_str: str, parameters: dict[str, object] | None = None):
            params = parameters or {}
            if "SELECT count()" in query_str:
                cnt = sum(1 for r in self.rows if r["event_id"] == params.get("event_id"))
                return _QueryResult([(cnt,)])
            if "SELECT toString(event_id)" in query_str:
                ids = set(params.get("event_ids", []))
                return _QueryResult([(r["event_id"],) for r in self.rows if r["event_id"] in ids])
            return _QueryResult([])

        def insert(self, _table: str, data: list[list[object]], column_names: list[str]) -> None:
            for row in data:
                self.rows.append(dict(zip(column_names, row)))

    class _FakeCHManager(ClickHouseConnectionManager):
        def __init__(self, fc: _FakeCHClient) -> None:
            super().__init__(Settings(clickhouse_enabled=True))
            self._fc = fc

        def connect(self):
            return self._fc

    fake_client = _FakeCHClient()
    ch_repo = ClickHouseActivityRepository(_FakeCHManager(fake_client))
    service = ActivityService(repository=ch_repo)

    result = service.ingest_activity_batch([_valid_simulator_event("evt-ch-batch-1")])
    assert result.status == "completed"
    assert result.accepted == 1
    assert result.storage_mode == "clickhouse"
    assert len(fake_client.rows) == 1


def test_readiness_endpoint_includes_ingestion_visibility() -> None:
    """GET /health/ready should include repository and simulator visibility without blocking liveness."""
    liveness = client.get("/health")
    assert liveness.status_code == 200
    assert liveness.json()["status"] == "healthy"

    ready = client.get("/health/ready")
    assert ready.status_code == 200
    body = ready.json()
    assert body["status"] == "ready"
    assert body["ingestion"]["status"] == "ready"
    assert body["ingestion"]["repository"] == "in-memory (session-only)"
    assert body["ingestion"]["simulator"]["configured"] is True
