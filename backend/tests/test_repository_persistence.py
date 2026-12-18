"""Tests for repository persistence abstraction and ClickHouse readiness."""

from datetime import datetime, timezone

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings
from app.core.exceptions import DuplicateActivityError
from app.db.clickhouse import ClickHouseConnectionManager, DatabaseConnectionError
from app.main import app
from app.models.activity import ActivitySource, DeveloperActivityEvent
from app.repositories.activity_repository import (
    ActivityRepository,
    ClickHouseActivityRepository,
    InMemoryActivityRepository,
    create_activity_repository,
)
from app.services.activity_service import ActivityService, activity_service


def _make_event(
    event_id: str = "evt-repo-1",
    developer_id: str = "dev-roshan",
    source: ActivitySource = ActivitySource.GITHUB,
) -> DeveloperActivityEvent:
    return DeveloperActivityEvent(
        event_id=event_id,
        developer_id=developer_id,
        source=source,
        event_type="commit_pushed",
        timestamp=datetime(2026, 12, 18, 10, 0, 0, tzinfo=timezone.utc),
        application="GitHub",
        activity_details={
            "developer_name": "Roshan",
            "duration_sec": 420,
            "category": "deep_work",
            "is_interruption": False,
            "context_tag": "CS-201",
        },
    )


def test_repository_interface_is_abstract() -> None:
    """ActivityRepository cannot be instantiated directly."""
    with pytest.raises(TypeError):
        ActivityRepository()  # type: ignore[abstract]


def test_in_memory_repository_insert_exists_and_duplicate() -> None:
    """InMemoryActivityRepository should insert, track existence, and reject duplicates."""
    repo = InMemoryActivityRepository()
    event = _make_event("evt-100")

    assert repo.exists("evt-100") is False
    stored = repo.insert_event(event)
    assert stored.event_id == "evt-100"
    assert repo.exists("evt-100") is True

    with pytest.raises(DuplicateActivityError):
        repo.insert_event(event)


def test_in_memory_repository_batch_insert_and_filtering() -> None:
    """InMemoryActivityRepository should support batch insertion and filtered retrieval."""
    repo = InMemoryActivityRepository()
    events = [
        _make_event("evt-1", developer_id="dev-1", source=ActivitySource.GITHUB),
        _make_event("evt-2", developer_id="dev-1", source=ActivitySource.SLACK),
        _make_event("evt-3", developer_id="dev-2", source=ActivitySource.VSCODE),
        _make_event("evt-1", developer_id="dev-1", source=ActivitySource.GITHUB),
    ]

    inserted = repo.insert_batch(events)
    assert [e.event_id for e in inserted] == ["evt-1", "evt-2", "evt-3"]
    assert len(repo.list_events()) == 3
    assert [e.event_id for e in repo.list_events(developer_id="dev-1")] == ["evt-1", "evt-2"]
    assert [e.event_id for e in repo.list_events(source=ActivitySource.VSCODE)] == ["evt-3"]
    assert len(repo.list_events(limit=2)) == 2


def test_activity_service_uses_injected_repository() -> None:
    """ActivityService should delegate ingestion and retrieval to its repository."""
    custom_repo = InMemoryActivityRepository()
    service = ActivityService(repository=custom_repo)

    response = service.ingest_activity(_make_event("evt-svc-1"))
    assert response.status == "accepted"
    assert response.storage_mode == "in-memory (session-only)"
    assert custom_repo.exists("evt-svc-1") is True

    listed = service.list_activities()
    assert listed.count == 1
    assert listed.activities[0].event_id == "evt-svc-1"


def test_repository_factory_respects_clickhouse_enabled_flag() -> None:
    """create_activity_repository should return InMemory when disabled and ClickHouse when enabled."""
    disabled_repo = create_activity_repository(Settings(clickhouse_enabled=False))
    assert isinstance(disabled_repo, InMemoryActivityRepository)

    enabled_repo = create_activity_repository(Settings(clickhouse_enabled=True))
    assert isinstance(enabled_repo, ClickHouseActivityRepository)


def test_database_disabled_startup_and_health_status() -> None:
    """ClickHouseConnectionManager should be a safe no-op when disabled."""
    manager = ClickHouseConnectionManager(Settings(clickhouse_enabled=False))
    assert manager.enabled is False
    assert manager.connect() is None
    assert manager.is_connected is False
    status_info = manager.health_status()
    assert status_info["enabled"] is False
    assert status_info["database"] == "cognistream"
    assert status_info["table"] == "activity_events"

    with TestClient(app) as client:
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "healthy"


def test_clickhouse_row_mapping_matches_schema() -> None:
    """ClickHouseActivityRepository.to_clickhouse_row should match cognistream.activity_events."""
    row = ClickHouseActivityRepository.to_clickhouse_row(_make_event("evt-ch-1"))
    assert set(row.keys()) == {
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
    }
    assert row["source"] == "github"
    assert row["duration_sec"] == 420
    assert row["is_interruption"] is False


def test_database_connection_error_returns_503(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """DatabaseConnectionError from repository should return structured 503 response."""

    def _db_down(_event: DeveloperActivityEvent) -> DeveloperActivityEvent:
        raise DatabaseConnectionError("ClickHouse unreachable")

    monkeypatch.setattr(activity_service.repository, "insert_event", _db_down)
    client = TestClient(app, raise_server_exceptions=False)

    response = client.post(
        "/api/v1/activities",
        json={
            "event_id": "evt-503",
            "developer_id": "dev-roshan",
            "source": "github",
            "event_type": "commit_pushed",
            "timestamp": "2026-12-18T10:00:00Z",
            "application": "GitHub",
            "activity_details": {},
        },
    )

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "DATABASE_UNAVAILABLE"


def test_api_list_activities_supports_optional_filters() -> None:
    """GET /api/v1/activities should filter by developer_id, source, and limit."""
    activity_service.clear()
    client = TestClient(app)

    for idx, (dev, src) in enumerate(
        [("dev-a", "github"), ("dev-a", "slack"), ("dev-b", "vscode")],
        start=1,
    ):
        client.post(
            "/api/v1/activities",
            json={
                "event_id": f"evt-filter-{idx}",
                "developer_id": dev,
                "source": src,
                "event_type": "activity",
                "timestamp": "2026-12-18T10:00:00Z",
                "application": "App",
                "activity_details": {},
            },
        )

    filtered = client.get("/api/v1/activities", params={"developer_id": "dev-a", "source": "slack"})
    assert filtered.status_code == 200
    assert filtered.json()["count"] == 1
    assert filtered.json()["activities"][0]["event_id"] == "evt-filter-2"

    limited = client.get("/api/v1/activities", params={"limit": 2})
    assert limited.status_code == 200
    assert limited.json()["count"] == 2
    activity_service.clear()
