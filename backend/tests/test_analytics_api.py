"""Tests for CogniStream developer analytics endpoints and AnalyticsService."""

from datetime import datetime, timezone

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings
from app.db.clickhouse import ClickHouseConnectionManager, DatabaseConnectionError
from app.main import app
from app.models.activity import ActivitySource, DeveloperActivityEvent
from app.repositories.activity_repository import ClickHouseActivityRepository
from app.services.activity_service import activity_service
from app.services.analytics_service import AnalyticsService

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_activities() -> None:
    """Ensure clean in-memory repository state before and after each test."""
    activity_service.clear()
    yield
    activity_service.clear()


def _seed_sample_events() -> None:
    events = [
        {
            "event_id": "evt-a1",
            "developer_id": "DEV-01",
            "source": "vscode",
            "event_type": "active_coding",
            "timestamp": "2026-12-20T09:00:00Z",
            "application": "VS Code",
            "activity_details": {
                "duration_sec": 1200,
                "category": "deep_work",
                "is_interruption": False,
                "context_tag": "CS-101",
            },
        },
        {
            "event_id": "evt-a2",
            "developer_id": "DEV-01",
            "source": "slack",
            "event_type": "slack_message_thread",
            "timestamp": "2026-12-20T09:25:00Z",
            "application": "Slack",
            "activity_details": {
                "duration_sec": 180,
                "category": "communication",
                "is_interruption": True,
                "context_tag": "#backend-alerts",
            },
        },
        {
            "event_id": "evt-a3",
            "developer_id": "DEV-01",
            "source": "github",
            "event_type": "pr_review",
            "timestamp": "2026-12-21T10:00:00Z",
            "application": "GitHub",
            "activity_details": {
                "duration_sec": 420,
                "category": "code_review",
                "is_interruption": True,
                "context_tag": "PR-55",
            },
        },
        {
            "event_id": "evt-b1",
            "developer_id": "DEV-02",
            "source": "vscode",
            "event_type": "active_coding",
            "timestamp": "2026-12-21T11:00:00Z",
            "application": "VS Code",
            "activity_details": {
                "duration_sec": 900,
                "category": "deep_work",
                "is_interruption": False,
                "context_tag": "CS-102",
            },
        },
    ]
    for payload in events:
        assert client.post("/api/v1/activities", json=payload).status_code == 201


def test_analytics_summary_and_date_filtering() -> None:
    """GET /api/v1/analytics/summary should aggregate real repository metrics."""
    _seed_sample_events()

    resp = client.get("/api/v1/analytics/summary")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_events"] == 4
    assert body["active_developer_count"] == 2
    assert body["active_developers"] == ["DEV-01", "DEV-02"]
    assert body["events_by_source"] == {"vscode": 2, "slack": 1, "github": 1}
    assert body["total_duration_sec"] == 2700
    assert body["total_duration_minutes"] == 45.0
    assert body["observation_period"]["span_hours"] == 26.0

    filtered = client.get(
        "/api/v1/analytics/summary",
        params={"start_date": "2026-12-21T00:00:00Z"},
    )
    assert filtered.status_code == 200
    assert filtered.json()["total_events"] == 2


def test_developer_analytics_success_and_invalid_ids() -> None:
    """GET /api/v1/analytics/developer/{id} should return aggregates or 404/422."""
    _seed_sample_events()

    resp = client.get("/api/v1/analytics/developer/DEV-01")
    assert resp.status_code == 200
    body = resp.json()
    assert body["developer_id"] == "DEV-01"
    assert body["total_events"] == 3
    assert body["total_duration_sec"] == 1800
    assert len(body["daily_aggregates"]) == 2
    assert len(body["timeline"]) == 3

    not_found = client.get("/api/v1/analytics/developer/UNKNOWN-DEV")
    assert not_found.status_code == 404

    blank_id = client.get("/api/v1/analytics/developer/%20%20%20")
    assert blank_id.status_code == 422


def test_focus_context_switching_and_interruptions_endpoints() -> None:
    """Focus, context-switching, and interruptions endpoints return real calculations."""
    _seed_sample_events()

    focus = client.get("/api/v1/analytics/focus")
    assert focus.status_code == 200
    focus_body = focus.json()
    assert focus_body["focus_event_count"] == 2
    assert focus_body["deep_work_duration_sec"] == 2100
    assert focus_body["deep_work_duration_minutes"] == 35.0
    assert focus_body["focus_ratio"] == 0.5
    assert "focus_fragmentation_index" in focus_body["pending_metrics"]

    cs = client.get("/api/v1/analytics/context-switching")
    assert cs.status_code == 200
    cs_body = cs.json()
    assert cs_body["observed_source_switches"] == 2
    assert cs_body["observed_context_tag_switches"] == 2
    assert "task_resumption_latency" in cs_body["pending_metrics"]

    interruptions = client.get("/api/v1/analytics/interruptions")
    assert interruptions.status_code == 200
    int_body = interruptions.json()
    assert int_body["interruption_count"] == 2
    assert int_body["interruption_percentage"] == 50.0
    assert int_body["interruptions_by_source"] == {"slack": 1, "github": 1}
    assert len(int_body["daily_interruption_trend"]) == 2


def test_analytics_empty_dataset_returns_zeroed_metrics() -> None:
    """All aggregate analytics endpoints should handle empty datasets cleanly."""
    assert client.get("/api/v1/analytics/summary").json()["total_events"] == 0
    assert client.get("/api/v1/analytics/focus").json()["deep_work_duration_sec"] == 0
    assert (
        client.get("/api/v1/analytics/context-switching").json()[
            "observed_source_switches"
        ]
        == 0
    )
    assert client.get("/api/v1/analytics/interruptions").json()["interruption_count"] == 0


def test_analytics_handles_repository_exception_with_503(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Repository failures during analytics queries should return 503."""

    def _boom(**_kwargs: object) -> list[DeveloperActivityEvent]:
        raise DatabaseConnectionError("ClickHouse down")

    monkeypatch.setattr(activity_service.repository, "list_events", _boom)
    safe_client = TestClient(app, raise_server_exceptions=False)

    resp = safe_client.get("/api/v1/analytics/summary")
    assert resp.status_code == 503
    assert resp.json()["error"]["code"] == "DATABASE_UNAVAILABLE"


def test_analytics_service_works_with_clickhouse_repository() -> None:
    """AnalyticsService should work identically over ClickHouseActivityRepository."""

    class _QueryResult:
        def __init__(self, rows: list[object]) -> None:
            self.result_rows = rows

    class _LocalFakeClient:
        def __init__(self) -> None:
            self.rows: list[dict[str, object]] = []

        def query(self, query_str: str, parameters: dict[str, object] | None = None):
            params = parameters or {}
            if "SELECT toString(event_id)" in query_str:
                ids = set(params.get("event_ids", []))
                return _QueryResult([(r["event_id"],) for r in self.rows if r["event_id"] in ids])
            cols = (
                "event_id",
                "developer_id",
                "developer_name",
                "timestamp",
                "duration_sec",
                "source",
                "event_type",
                "category",
                "is_interruption",
                "context_tag",
                "metadata",
            )
            return _QueryResult([tuple(r[c] for c in cols) for r in self.rows])

        def insert(self, _table: str, data: list[list[object]], column_names: list[str]) -> None:
            for row in data:
                self.rows.append(dict(zip(column_names, row)))

    class _LocalFakeManager(ClickHouseConnectionManager):
        def __init__(self, fc: _LocalFakeClient) -> None:
            super().__init__(Settings(clickhouse_enabled=True))
            self._fc = fc

        def connect(self):
            return self._fc

    ch_repo = ClickHouseActivityRepository(_LocalFakeManager(_LocalFakeClient()))
    ch_repo.insert_batch(
        [
            DeveloperActivityEvent(
                event_id="evt-ch-a1",
                developer_id="DEV-01",
                source=ActivitySource.VSCODE,
                event_type="active_coding",
                timestamp=datetime(2026, 12, 21, 9, 0, 0, tzinfo=timezone.utc),
                application="VS Code",
                activity_details={"duration_sec": 600, "category": "deep_work", "is_interruption": False},
            )
        ]
    )

    service = AnalyticsService(repository=ch_repo)
    summary = service.get_summary()
    assert summary.total_events == 1
    assert summary.storage_mode == "clickhouse"
    assert summary.total_duration_minutes == 10.0


@pytest.mark.parametrize(
    "endpoint",
    [
        "/api/v1/analytics/summary",
        "/api/v1/analytics/developer/DEV-01",
        "/api/v1/analytics/focus",
        "/api/v1/analytics/context-switching",
        "/api/v1/analytics/interruptions",
    ],
)
def test_analytics_rejects_inverted_date_range(endpoint: str) -> None:
    """All analytics endpoints should reject start_date > end_date with 422."""
    resp = client.get(
        endpoint,
        params={
            "start_date": "2026-12-22T00:00:00Z",
            "end_date": "2026-12-20T00:00:00Z",
        },
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "INVALID_DATE_RANGE"


def test_analytics_deduplicates_events_and_handles_missing_or_invalid_metadata() -> None:
    """AnalyticsService should deduplicate event_ids and tolerate invalid durations."""
    dup_event = DeveloperActivityEvent(
        event_id="evt-dup",
        developer_id="DEV-01",
        source=ActivitySource.VSCODE,
        event_type="active_coding",
        timestamp=datetime(2026, 12, 22, 9, 0, 0, tzinfo=timezone.utc),
        application="VS Code",
        activity_details={"duration_sec": 600, "category": "deep_work", "is_interruption": False},
    )
    bad_duration_event = DeveloperActivityEvent(
        event_id="evt-bad-dur",
        developer_id="DEV-01",
        source=ActivitySource.VSCODE,
        event_type="active_coding",
        timestamp=datetime(2026, 12, 22, 9, 15, 0, tzinfo=timezone.utc),
        application="VS Code",
        activity_details={"duration_sec": -50, "is_interruption": True},
    )

    class _DupRepo:
        storage_mode = "mock"

        def list_events(self, **_kwargs: object) -> list[DeveloperActivityEvent]:
            return [dup_event, dup_event, bad_duration_event]

    service = AnalyticsService(repository=_DupRepo())  # type: ignore[arg-type]
    summary = service.get_summary()
    assert summary.total_events == 2
    assert summary.total_duration_sec == 600

    focus = service.get_focus_analytics()
    # bad_duration_event has is_interruption=True, so only evt-dup counts as focus
    assert focus.focus_event_count == 1
    assert focus.deep_work_duration_sec == 600


def test_clickhouse_repository_passes_date_filters_to_sql() -> None:
    """ClickHouseActivityRepository.list_events should include start_date and end_date in SQL."""

    class _QueryResult:
        def __init__(self) -> None:
            self.result_rows: list[object] = []

    class _CaptureClient:
        def __init__(self) -> None:
            self.last_query = ""
            self.last_params: dict[str, object] = {}

        def query(self, query_str: str, parameters: dict[str, object] | None = None):
            self.last_query = query_str
            self.last_params = parameters or {}
            return _QueryResult()

    class _CaptureManager(ClickHouseConnectionManager):
        def __init__(self, fc: _CaptureClient) -> None:
            super().__init__(Settings(clickhouse_enabled=True))
            self._fc = fc

        def connect(self):
            return self._fc

    capture = _CaptureClient()
    ch_repo = ClickHouseActivityRepository(_CaptureManager(capture))
    start = datetime(2026, 12, 20, 0, 0, 0, tzinfo=timezone.utc)
    end = datetime(2026, 12, 22, 0, 0, 0, tzinfo=timezone.utc)

    ch_repo.list_events(developer_id="DEV-01", start_date=start, end_date=end, limit=10)
    assert "timestamp >= %(start_date)s" in capture.last_query
    assert "timestamp <= %(end_date)s" in capture.last_query
    assert capture.last_params["developer_id"] == "DEV-01"
    assert capture.last_params["limit"] == 10
