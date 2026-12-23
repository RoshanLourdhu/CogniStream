"""Tests for Developer Coding Session Analytics and GET /api/v1/analytics/sessions."""

from datetime import datetime, timezone

from fastapi import HTTPException
from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings
from app.main import app
from app.models.activity import ActivitySource, DeveloperActivityEvent
from app.services.activity_service import activity_service
from app.services.analytics_service import AnalyticsService

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_session_store() -> None:
    """Clear repository before and after each test."""
    activity_service.clear()
    yield
    activity_service.clear()


def _coding_event(
    event_id: str,
    developer_id: str = "DEV-01",
    timestamp: datetime | None = None,
    duration_sec: int = 300,
    event_type: str = "active_coding",
) -> DeveloperActivityEvent:
    return DeveloperActivityEvent(
        event_id=event_id,
        developer_id=developer_id,
        source=ActivitySource.VSCODE,
        event_type=event_type,
        timestamp=timestamp or datetime(2026, 12, 23, 9, 0, 0, tzinfo=timezone.utc),
        application="VS Code",
        activity_details={
            "duration_sec": duration_sec,
            "category": "deep_work",
            "is_interruption": False,
        },
    )


def _non_coding_event(
    event_id: str,
    developer_id: str = "DEV-01",
    timestamp: datetime | None = None,
    duration_sec: int = 120,
) -> DeveloperActivityEvent:
    return DeveloperActivityEvent(
        event_id=event_id,
        developer_id=developer_id,
        source=ActivitySource.SLACK,
        event_type="slack_message_thread",
        timestamp=timestamp or datetime(2026, 12, 23, 9, 10, 0, tzinfo=timezone.utc),
        application="Slack",
        activity_details={
            "duration_sec": duration_sec,
            "category": "communication",
            "is_interruption": True,
        },
    )


def test_single_coding_event_creates_one_session() -> None:
    """A single coding event should form one coding session."""
    activity_service.ingest_activity(_coding_event("evt-1", duration_sec=600))

    resp = client.get("/api/v1/analytics/sessions")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_coding_sessions"] == 1
    assert body["total_coding_duration_seconds"] == 600
    assert body["total_coding_duration_minutes"] == 10.0
    assert body["session_gap_threshold_seconds"] == 300
    assert body["sessions"][0]["session_id"] == "DEV-01_1"
    assert body["sessions"][0]["event_count"] == 1


def test_multiple_coding_events_within_threshold_merge_without_counting_idle_gap() -> None:
    """Events within 300s gap merge into one session; idle gap is not active duration."""
    # Event 1: 09:00:00 -> 09:05:00 (300s)
    # Gap: 180s (<= 300s)
    # Event 2: 09:08:00 -> 09:13:00 (300s)
    activity_service.ingest_activity(
        _coding_event(
            "evt-1",
            timestamp=datetime(2026, 12, 23, 9, 0, 0, tzinfo=timezone.utc),
            duration_sec=300,
        )
    )
    activity_service.ingest_activity(
        _coding_event(
            "evt-2",
            timestamp=datetime(2026, 12, 23, 9, 8, 0, tzinfo=timezone.utc),
            duration_sec=300,
        )
    )

    body = client.get("/api/v1/analytics/sessions").json()
    assert body["total_coding_sessions"] == 1
    assert body["total_coding_duration_seconds"] == 600
    assert body["sessions"][0]["elapsed_span_seconds"] == 780
    assert body["sessions"][0]["event_count"] == 2


def test_gap_exceeding_threshold_starts_new_session() -> None:
    """An inactivity gap > 300s should split into two sessions."""
    # Event 1: 09:00:00 -> 09:05:00 (300s)
    # Gap: 400s (> 300s)
    # Event 2: 09:11:40 -> 09:16:40 (300s)
    activity_service.ingest_activity(
        _coding_event(
            "evt-1",
            timestamp=datetime(2026, 12, 23, 9, 0, 0, tzinfo=timezone.utc),
            duration_sec=300,
        )
    )
    activity_service.ingest_activity(
        _coding_event(
            "evt-2",
            timestamp=datetime(2026, 12, 23, 9, 11, 40, tzinfo=timezone.utc),
            duration_sec=300,
        )
    )

    body = client.get("/api/v1/analytics/sessions").json()
    assert body["total_coding_sessions"] == 2
    assert [s["session_id"] for s in body["sessions"]] == ["DEV-01_1", "DEV-01_2"]


def test_multiple_developers_and_mixed_non_coding_events() -> None:
    """Sessions must not mix developers, and non-coding/interruption events break sessions."""
    # DEV-01: coding -> slack interruption -> coding (2 sessions)
    activity_service.ingest_activity(
        _coding_event("d1-1", "DEV-01", datetime(2026, 12, 23, 9, 0, 0, tzinfo=timezone.utc), 300)
    )
    activity_service.ingest_activity(
        _non_coding_event("d1-int", "DEV-01", datetime(2026, 12, 23, 9, 6, 0, tzinfo=timezone.utc), 60)
    )
    activity_service.ingest_activity(
        _coding_event("d1-2", "DEV-01", datetime(2026, 12, 23, 9, 8, 0, tzinfo=timezone.utc), 600)
    )
    # DEV-02: single coding event (1 session)
    activity_service.ingest_activity(
        _coding_event("d2-1", "DEV-02", datetime(2026, 12, 23, 9, 3, 0, tzinfo=timezone.utc), 900)
    )

    body = client.get("/api/v1/analytics/sessions").json()
    assert body["total_coding_sessions"] == 3
    assert body["sessions_by_developer"] == {"DEV-01": 2, "DEV-02": 1}
    assert body["total_coding_duration_seconds"] == 1800
    assert body["average_session_duration_minutes"] == 10.0
    assert body["longest_session_duration_minutes"] == 15.0
    assert body["shortest_session_duration_minutes"] == 5.0


def test_overlapping_event_durations_not_double_counted() -> None:
    """Overlapping active coding intervals should be merged instead of summed."""
    # [09:00, 09:10] and [09:05, 09:15] -> merged 900s (15 min), not 1200s
    activity_service.ingest_activity(
        _coding_event(
            "ov-1",
            timestamp=datetime(2026, 12, 23, 9, 0, 0, tzinfo=timezone.utc),
            duration_sec=600,
        )
    )
    activity_service.ingest_activity(
        _coding_event(
            "ov-2",
            timestamp=datetime(2026, 12, 23, 9, 5, 0, tzinfo=timezone.utc),
            duration_sec=600,
        )
    )

    body = client.get("/api/v1/analytics/sessions").json()
    assert body["total_coding_sessions"] == 1
    assert body["total_coding_duration_seconds"] == 900
    assert body["total_coding_duration_minutes"] == 15.0


def test_unordered_input_duplicates_and_naive_timestamps() -> None:
    """Service should sort chronologically, deduplicate event_ids, and normalize naive timestamps."""
    e1 = _coding_event(
        "evt-u1",
        timestamp=datetime(2026, 12, 23, 9, 0, 0),  # naive datetime
        duration_sec=300,
    )
    e2 = _coding_event(
        "evt-u2",
        timestamp=datetime(2026, 12, 23, 9, 4, 0, tzinfo=timezone.utc),
        duration_sec=300,
    )

    class _UnorderedDupRepo:
        storage_mode = "mock"

        def list_events(self, **_kwargs: object) -> list[DeveloperActivityEvent]:
            return [e2, e1, e2]

    service = AnalyticsService(repository=_UnorderedDupRepo())  # type: ignore[arg-type]
    result = service.get_coding_sessions_analytics()
    assert result.total_coding_sessions == 1
    # [09:00, 09:05] merged with [09:04, 09:09] -> 540s
    assert result.total_coding_duration_seconds == 540
    assert result.sessions[0].event_count == 2


def test_empty_dataset_and_filters() -> None:
    """Empty datasets, date filters, and developer filters should behave consistently."""
    empty = client.get("/api/v1/analytics/sessions").json()
    assert empty["total_coding_sessions"] == 0
    assert empty["total_coding_duration_seconds"] == 0
    assert empty["sessions"] == []

    activity_service.ingest_activity(
        _coding_event("f-1", "DEV-01", datetime(2026, 12, 22, 9, 0, 0, tzinfo=timezone.utc), 300)
    )
    activity_service.ingest_activity(
        _coding_event("f-2", "DEV-02", datetime(2026, 12, 23, 9, 0, 0, tzinfo=timezone.utc), 600)
    )

    filtered = client.get(
        "/api/v1/analytics/sessions",
        params={"developer_id": "DEV-02", "start_date": "2026-12-23T00:00:00Z"},
    ).json()
    assert filtered["total_coding_sessions"] == 1
    assert filtered["sessions"][0]["developer_id"] == "DEV-02"
    assert filtered["daily_session_count"] == {"2026-12-23": 1}

    bad_range = client.get(
        "/api/v1/analytics/sessions",
        params={"start_date": "2026-12-24T00:00:00Z", "end_date": "2026-12-22T00:00:00Z"},
    )
    assert bad_range.status_code == 422
    assert bad_range.json()["error"]["code"] == "INVALID_DATE_RANGE"


def test_invalid_session_threshold_configuration() -> None:
    """Non-positive CODING_SESSION_GAP_SECONDS or service threshold should be rejected."""
    with pytest.raises(ValueError, match="positive integer"):
        Settings(coding_session_gap_seconds=0)

    service = AnalyticsService()
    with pytest.raises(HTTPException) as exc_info:
        service.get_coding_sessions_analytics(session_gap_seconds=-5)
    assert exc_info.value.status_code == 422
