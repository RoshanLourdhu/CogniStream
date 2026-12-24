"""Tests for centralized canonical activity event classification and cross-branch compatibility."""

from datetime import datetime, timezone

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings
from app.core.event_classification import (
    CanonicalEventType,
    classify_activity_event,
    classify_event_type,
    is_eligible_coding_event,
)
from app.db.clickhouse import ClickHouseConnectionManager
from app.main import app
from app.models.activity import ActivitySource, DeveloperActivityEvent
from app.repositories.activity_repository import ClickHouseActivityRepository
from app.services.activity_service import activity_service
from app.services.event_normalizer import normalize_simulator_event

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_store() -> None:
    """Clear repository before and after each test."""
    activity_service.clear()
    yield
    activity_service.clear()


@pytest.mark.parametrize(
    ("raw_type", "expected"),
    [
        ("coding", CanonicalEventType.CODING),
        ("active_coding", CanonicalEventType.CODING),
        (" ACTIVE_CODING ", CanonicalEventType.CODING),
        ("communication", CanonicalEventType.COMMUNICATION),
        ("message", CanonicalEventType.COMMUNICATION),
        ("slack_message_thread", CanonicalEventType.COMMUNICATION),
        ("interruption", CanonicalEventType.INTERRUPTION),
        ("idle", CanonicalEventType.IDLE),
        ("idle_period", CanonicalEventType.IDLE),
        ("blocker", CanonicalEventType.BLOCKER),
        ("issue_blocker_flagged", CanonicalEventType.BLOCKER),
        ("pull_request", CanonicalEventType.PULL_REQUEST),
        ("pull_request_opened", CanonicalEventType.PULL_REQUEST),
        ("pr_opened", CanonicalEventType.PULL_REQUEST),
        ("PR_Review", CanonicalEventType.PULL_REQUEST),
        ("pr_merged", CanonicalEventType.PULL_REQUEST),
        ("custom_unknown_event", CanonicalEventType.OTHER),
        ("", CanonicalEventType.OTHER),
        ("   ", CanonicalEventType.OTHER),
        (None, CanonicalEventType.OTHER),
    ],
)
def test_classify_event_type_canonical_mapping(
    raw_type: str | None,
    expected: CanonicalEventType,
) -> None:
    """All supported aliases, case variants, unknowns, and missing values map deterministically."""
    assert classify_event_type(raw_type) == expected


def test_communication_is_not_automatically_classified_as_interruption() -> None:
    """Explicit is_interruption=False must be preserved for communication events."""
    classified = classify_activity_event(
        event_type="slack_message_thread",
        category="communication",
        is_interruption=False,
    )
    assert classified.canonical_event_type == CanonicalEventType.COMMUNICATION
    assert classified.original_event_type == "slack_message_thread"
    assert classified.is_interruption is False

    assert is_eligible_coding_event(
        event_type="active_coding", category="deep_work", is_interruption=False
    ) is True
    assert is_eligible_coding_event(
        event_type="coding", category=None, is_interruption=True
    ) is False


def test_normalizer_preserves_original_fields_metadata_and_does_not_mutate() -> None:
    """normalize_simulator_event should add canonical_event_type without mutating input."""
    raw = {
        "event_id": "evt-cls-1",
        "developer_id": "DEV-01",
        "developer_name": "Arjun Mehta",
        "timestamp": "2026-12-24T09:00:00Z",
        "duration_sec": 600,
        "source": "vscode_activitywatch",
        "event_type": "active_coding",
        "category": "deep_work",
        "is_interruption": False,
        "context_tag": "CS-105",
        "metadata": {"file_name": "main.py"},
    }
    raw_snapshot = dict(raw)
    raw_metadata_snapshot = dict(raw["metadata"])  # type: ignore[arg-type]

    normalized = normalize_simulator_event(raw)

    assert raw == raw_snapshot
    assert raw["metadata"] == raw_metadata_snapshot
    assert normalized.source == ActivitySource.VSCODE
    assert normalized.event_type == "active_coding"
    assert normalized.activity_details["raw_source"] == "vscode_activitywatch"
    assert normalized.activity_details["canonical_event_type"] == "coding"
    assert normalized.activity_details["original_event_type"] == "active_coding"
    assert normalized.activity_details["file_name"] == "main.py"
    assert normalized.activity_details["is_interruption"] is False


def test_equivalent_coding_and_active_coding_produce_identical_session_results() -> None:
    """Nisha's `coding` and Sam's `active_coding` must produce identical coding-session metrics."""
    def _run_for_type(event_type_name: str) -> dict[str, object]:
        activity_service.clear()
        events = [
            {
                "event_id": f"evt-{event_type_name}-1",
                "developer_id": "DEV-01",
                "source": "vscode",
                "event_type": event_type_name,
                "timestamp": "2026-12-24T09:00:00Z",
                "application": "VS Code",
                "activity_details": {"duration_sec": 300, "is_interruption": False},
            },
            {
                "event_id": f"evt-{event_type_name}-2",
                "developer_id": "DEV-01",
                "source": "vscode",
                "event_type": event_type_name,
                "timestamp": "2026-12-24T09:07:00Z",
                "application": "VS Code",
                "activity_details": {"duration_sec": 600, "is_interruption": False},
            },
        ]
        for ev in events:
            assert client.post("/api/v1/activities", json=ev).status_code == 201
        return client.get("/api/v1/analytics/sessions").json()

    coding_res = _run_for_type("coding")
    active_coding_res = _run_for_type("active_coding")

    assert coding_res["total_coding_sessions"] == active_coding_res["total_coding_sessions"] == 1
    assert (
        coding_res["total_coding_duration_seconds"]
        == active_coding_res["total_coding_duration_seconds"]
        == 900
    )
    assert coding_res["sessions"][0]["event_count"] == active_coding_res["sessions"][0]["event_count"] == 2


def test_historical_stored_events_and_clickhouse_roundtrip_remain_compatible() -> None:
    """Events without canonical_event_type in metadata still classify and round-trip cleanly."""
    historical = DeveloperActivityEvent(
        event_id="evt-hist-1",
        developer_id="DEV-02",
        source=ActivitySource.VSCODE,
        event_type="coding",
        timestamp=datetime(2026, 12, 20, 10, 0, 0, tzinfo=timezone.utc),
        application="VS Code",
        activity_details={"duration_sec": 450},
    )
    activity_service.ingest_activity(historical)
    assert client.get("/api/v1/analytics/focus").json()["deep_work_duration_sec"] == 450

    row = ClickHouseActivityRepository.to_clickhouse_row(historical)
    restored = ClickHouseActivityRepository.from_clickhouse_row(row)
    assert restored.event_type == "coding"
    assert restored.source == ActivitySource.VSCODE
    assert restored.activity_details["duration_sec"] == 450

    # Ensure ClickHouseConnectionManager can still be constructed safely
    assert ClickHouseConnectionManager(Settings(clickhouse_enabled=False)).enabled is False
