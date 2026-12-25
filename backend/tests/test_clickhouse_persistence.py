"""Unit tests for ClickHouse connection manager and ClickHouseActivityRepository."""

from datetime import datetime, timezone
import sys
import types
from typing import Any
import uuid

import pytest

from app.core.config import Settings
from app.core.exceptions import DuplicateActivityError
from app.db.clickhouse import ClickHouseConnectionManager, DatabaseConnectionError
from app.models.activity import ActivitySource, DeveloperActivityEvent
from app.repositories.activity_repository import ClickHouseActivityRepository


class _FakeQueryResult:
    def __init__(self, result_rows: list[Any]) -> None:
        self.result_rows = result_rows


class _FakeClickHouseClient:
    """In-memory mock mimicking clickhouse_connect client query/insert/ping/close."""

    def __init__(self) -> None:
        self.rows: list[dict[str, Any]] = []
        self.queries: list[tuple[str, dict[str, Any]]] = []
        self.pinged = False
        self.closed = False

    def ping(self) -> None:
        self.pinged = True

    def close(self) -> None:
        self.closed = True

    def query(self, query_str: str, parameters: dict[str, Any] | None = None) -> _FakeQueryResult:
        params = parameters or {}
        self.queries.append((query_str, params))

        if "SELECT count()" in query_str:
            target_id = params.get("event_id")
            count = sum(1 for row in self.rows if row["event_id"] == target_id)
            return _FakeQueryResult([(count,)])

        if "SELECT toString(event_id)" in query_str:
            target_ids = set(params.get("event_ids", []))
            existing = [(row["event_id"],) for row in self.rows if row["event_id"] in target_ids]
            return _FakeQueryResult(existing)

        filtered = list(self.rows)
        if "developer_id" in params:
            filtered = [r for r in filtered if r["developer_id"] == params["developer_id"]]
        if "source" in params:
            filtered = [r for r in filtered if r["source"] == params["source"]]
        filtered.sort(key=lambda r: r["timestamp"], reverse=True)
        if "limit" in params:
            filtered = filtered[: int(params["limit"])]

        columns = (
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
        return _FakeQueryResult([tuple(r[c] for c in columns) for r in filtered])

    def insert(
        self,
        _table: str,
        data: list[list[Any]],
        column_names: list[str],
    ) -> None:
        for values in data:
            self.rows.append(dict(zip(column_names, values)))


class _FakeManager(ClickHouseConnectionManager):
    def __init__(self, fake_client: _FakeClickHouseClient) -> None:
        super().__init__(Settings(clickhouse_enabled=True))
        self._fake_client = fake_client

    def connect(self) -> _FakeClickHouseClient:
        self._client = self._fake_client
        return self._fake_client


def _make_event(
    event_id: str = "evt-ch-1",
    developer_id: str = "dev-roshan",
    source: ActivitySource = ActivitySource.GITHUB,
    minute: int = 0,
) -> DeveloperActivityEvent:
    return DeveloperActivityEvent(
        event_id=event_id,
        developer_id=developer_id,
        source=source,
        event_type="commit_pushed",
        timestamp=datetime(2026, 12, 19, 10, minute, 0, tzinfo=timezone.utc),
        application="GitHub" if source == ActivitySource.GITHUB else "VS Code",
        activity_details={
            "developer_name": "Roshan",
            "duration_sec": 300,
            "category": "deep_work",
            "is_interruption": False,
            "context_tag": "CS-301",
        },
    )


def test_clickhouse_connection_initialization_and_close(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ClickHouseConnectionManager should initialize, ping, and close client when enabled."""
    fake_client = _FakeClickHouseClient()
    fake_module = types.ModuleType("clickhouse_connect")
    fake_module.get_client = lambda **_kwargs: fake_client  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "clickhouse_connect", fake_module)

    manager = ClickHouseConnectionManager(Settings(clickhouse_enabled=True))
    client = manager.connect()
    assert client is fake_client
    assert fake_client.pinged is True
    assert manager.is_connected is True

    manager.close()
    assert fake_client.closed is True
    assert manager.is_connected is False


def test_clickhouse_connection_failure_raises_database_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Connection errors should raise DatabaseConnectionError cleanly."""
    fake_module = types.ModuleType("clickhouse_connect")

    def _fail_client(**_kwargs: Any) -> None:
        raise OSError("Connection refused")

    fake_module.get_client = _fail_client  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "clickhouse_connect", fake_module)

    manager = ClickHouseConnectionManager(Settings(clickhouse_enabled=True))
    with pytest.raises(DatabaseConnectionError, match="Failed to connect"):
        manager.connect()


def test_clickhouse_single_insert_and_duplicate_protection() -> None:
    """ClickHouseActivityRepository should insert once and reject duplicate event_id."""
    fake_client = _FakeClickHouseClient()
    repo = ClickHouseActivityRepository(_FakeManager(fake_client))
    event = _make_event(str(uuid.uuid4()))

    stored = repo.insert_event(event)
    assert stored.event_id == event.event_id
    assert len(fake_client.rows) == 1

    with pytest.raises(DuplicateActivityError):
        repo.insert_event(event)


def test_clickhouse_batch_insert_deduplicates_and_maps_rows() -> None:
    """insert_batch should skip intra-batch and already-stored duplicates."""
    fake_client = _FakeClickHouseClient()
    repo = ClickHouseActivityRepository(_FakeManager(fake_client))

    first = _make_event("evt-batch-1", minute=1)
    second = _make_event("evt-batch-2", minute=2)
    inserted = repo.insert_batch([first, second, first])

    assert [e.event_id for e in inserted] == ["evt-batch-1", "evt-batch-2"]
    assert len(fake_client.rows) == 2

    # Second batch containing an already-persisted event and a new event
    third = _make_event("evt-batch-3", minute=3)
    inserted_again = repo.insert_batch([second, third])
    assert [e.event_id for e in inserted_again] == ["evt-batch-3"]
    assert len(fake_client.rows) == 3


def test_clickhouse_row_round_trip_and_filtered_retrieval() -> None:
    """list_events should filter by developer_id, source, limit and deserialize rows."""
    fake_client = _FakeClickHouseClient()
    repo = ClickHouseActivityRepository(_FakeManager(fake_client))

    repo.insert_batch(
        [
            _make_event("evt-1", developer_id="dev-a", source=ActivitySource.GITHUB, minute=1),
            _make_event("evt-2", developer_id="dev-a", source=ActivitySource.VSCODE, minute=2),
            _make_event("evt-3", developer_id="dev-b", source=ActivitySource.GITHUB, minute=3),
        ]
    )

    all_events = repo.list_events()
    assert [e.event_id for e in all_events] == ["evt-3", "evt-2", "evt-1"]

    dev_a = repo.list_events(developer_id="dev-a")
    assert [e.event_id for e in dev_a] == ["evt-2", "evt-1"]

    vscode_only = repo.list_events(source=ActivitySource.VSCODE)
    assert len(vscode_only) == 1
    assert vscode_only[0].event_id == "evt-2"
    assert vscode_only[0].application == "VS Code"
    assert vscode_only[0].activity_details["duration_sec"] == 300

    limited = repo.list_events(limit=2)
    assert len(limited) == 2


@pytest.mark.parametrize(
    ("event_type", "canonical", "is_interruption"),
    [
        ("coding", "coding", False),
        ("active_coding", "coding", False),
        ("communication", "communication", False),
        ("interruption", "interruption", True),
        ("idle", "idle", False),
        ("blocker", "blocker", True),
        ("pull_request", "pull_request", True),
        ("custom_unknown", "other", False),
    ],
)
def test_clickhouse_preserves_canonical_event_metadata(
    event_type: str,
    canonical: str,
    is_interruption: bool,
) -> None:
    """All Day 11 canonical event types should survive ClickHouse serialization/deserialization."""
    event = DeveloperActivityEvent(
        event_id=f"evt-canon-{event_type}",
        developer_id="dev-roshan",
        source=ActivitySource.VSCODE,
        event_type=event_type,
        timestamp=datetime(2026, 12, 25, 10, 0, 0, tzinfo=timezone.utc),
        application="VS Code",
        activity_details={
            "canonical_event_type": canonical,
            "original_event_type": event_type,
            "raw_source": "vscode_activitywatch",
            "is_interruption": is_interruption,
        },
    )

    row = ClickHouseActivityRepository.to_clickhouse_row(event)
    restored = ClickHouseActivityRepository.from_clickhouse_row(row)

    assert restored.event_id == event.event_id
    assert restored.event_type == event_type
    assert restored.source == ActivitySource.VSCODE
    assert restored.activity_details["canonical_event_type"] == canonical
    assert restored.activity_details["original_event_type"] == event_type
    assert restored.activity_details["raw_source"] == "vscode_activitywatch"
    assert restored.activity_details["is_interruption"] is is_interruption


def test_clickhouse_from_row_handles_malformed_metadata_and_legacy_source() -> None:
    """Historical rows with malformed metadata JSON or vscode_activitywatch source deserialize safely."""
    legacy_row = {
        "event_id": str(uuid.uuid4()),
        "developer_id": "dev-legacy",
        "developer_name": "Legacy Dev",
        "timestamp": datetime(2026, 12, 18, 8, 0, 0, tzinfo=timezone.utc),
        "duration_sec": 240,
        "source": "vscode_activitywatch",
        "event_type": "coding",
        "category": "deep_work",
        "is_interruption": False,
        "context_tag": "CS-10",
        "metadata": "{not-valid-json",
    }

    restored = ClickHouseActivityRepository.from_clickhouse_row(legacy_row)
    assert restored.source == ActivitySource.VSCODE
    assert restored.application == "VS Code"
    assert restored.activity_details["raw_source"] == "vscode_activitywatch"
    assert restored.activity_details["duration_sec"] == 240
