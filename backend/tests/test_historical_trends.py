"""Tests for Historical Developer Productivity Trends Analytics (`GET /api/v1/analytics/trends`)."""

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
import pytest

from app.main import app
from app.models.activity import ActivitySource, DeveloperActivityEvent
from app.models.analytics import HistoricalTrendsResponse
from app.services.activity_service import activity_service

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_store() -> None:
    """Clear repository before and after each test."""
    activity_service.clear()
    yield
    activity_service.clear()


def _event(
    event_id: str,
    developer_id: str = "DEV-01",
    source: ActivitySource = ActivitySource.VSCODE,
    event_type: str = "active_coding",
    timestamp: datetime | None = None,
    duration_sec: int = 300,
    category: str | None = "deep_work",
    context_tag: str | None = "CS-101",
    is_interruption: bool | None = False,
) -> DeveloperActivityEvent:
    details: dict[str, object] = {"duration_sec": duration_sec}
    if category is not None:
        details["category"] = category
    if context_tag is not None:
        details["context_tag"] = context_tag
    if is_interruption is not None:
        details["is_interruption"] = is_interruption

    return DeveloperActivityEvent(
        event_id=event_id,
        developer_id=developer_id,
        source=source,
        event_type=event_type,
        timestamp=timestamp or datetime(2026, 12, 20, 9, 0, 0, tzinfo=timezone.utc),
        application="App",
        activity_details=details,
    )


def test_daily_trends_aggregation_and_schema_validation() -> None:
    """Daily trends aggregate activity, coding, communication, and interruption counts."""
    day1 = datetime(2026, 12, 20, 9, 0, 0, tzinfo=timezone.utc)
    day2 = datetime(2026, 12, 21, 10, 0, 0, tzinfo=timezone.utc)

    activity_service.ingest_activity(
        _event("e1", timestamp=day1, duration_sec=600, event_type="active_coding", category="deep_work")
    )
    activity_service.ingest_activity(
        _event(
            "e2",
            source=ActivitySource.SLACK,
            event_type="slack_message_thread",
            timestamp=day1 + timedelta(minutes=15),
            duration_sec=120,
            category="communication",
            is_interruption=False,
        )
    )
    activity_service.ingest_activity(
        _event(
            "e3",
            source=ActivitySource.SLACK,
            event_type="interruption",
            timestamp=day2,
            duration_sec=60,
            category="interruption",
            is_interruption=True,
        )
    )

    resp = client.get("/api/v1/analytics/trends")
    assert resp.status_code == 200
    parsed = HistoricalTrendsResponse.model_validate(resp.json())

    assert parsed.has_data is True
    assert parsed.granularity.value == "daily"
    assert parsed.total_events == 3
    assert parsed.total_buckets == 2
    assert len(parsed.daily_trends) == 2
    assert len(parsed.trends) == 2
    assert parsed.trends[0].date == "2026-12-20"
    assert parsed.trends[0].total_events == 2
    assert parsed.trends[0].coding_events == 1
    assert parsed.trends[0].communication_events == 1
    assert parsed.trends[0].interruption_events == 0
    assert parsed.trends[1].date == "2026-12-21"
    assert parsed.trends[1].interruption_events == 1


def test_weekly_iso_monday_aggregation() -> None:
    """Weekly granularity groups events by ISO Monday week start."""
    w1_mon = datetime(2026, 12, 21, 9, 0, 0, tzinfo=timezone.utc)
    w1_wed = datetime(2026, 12, 23, 14, 0, 0, tzinfo=timezone.utc)
    w2_mon = datetime(2026, 12, 28, 9, 0, 0, tzinfo=timezone.utc)

    activity_service.ingest_activity(_event("w1", timestamp=w1_mon, duration_sec=300))
    activity_service.ingest_activity(_event("w2", timestamp=w1_wed, duration_sec=400))
    activity_service.ingest_activity(_event("w3", timestamp=w2_mon, duration_sec=500))

    resp = client.get("/api/v1/analytics/trends?granularity=weekly")
    assert resp.status_code == 200
    parsed = HistoricalTrendsResponse.model_validate(resp.json())

    assert parsed.granularity.value == "weekly"
    assert parsed.total_buckets == 2
    assert parsed.daily_trends == []
    assert parsed.trends[0].date == "2026-12-21"
    assert parsed.trends[0].total_events == 2
    assert parsed.trends[1].date == "2026-12-28"
    assert parsed.trends[1].total_events == 1


def test_multiple_developers_and_developer_comparisons() -> None:
    """Developer comparisons summarize per-developer trends accurately."""
    ts = datetime(2026, 12, 20, 9, 0, 0, tzinfo=timezone.utc)
    activity_service.ingest_activity(_event("d1-1", developer_id="DEV-01", timestamp=ts, duration_sec=600))
    activity_service.ingest_activity(
        _event("d1-2", developer_id="DEV-01", timestamp=ts + timedelta(minutes=2), duration_sec=600)
    )
    activity_service.ingest_activity(
        _event(
            "d2-1",
            developer_id="DEV-02",
            source=ActivitySource.SLACK,
            event_type="interruption",
            timestamp=ts,
            duration_sec=120,
            category="interruption",
            is_interruption=True,
        )
    )

    resp = client.get("/api/v1/analytics/trends")
    assert resp.status_code == 200
    parsed = HistoricalTrendsResponse.model_validate(resp.json())

    dev_ids = {item.developer_id for item in parsed.developer_comparisons}
    assert dev_ids == {"DEV-01", "DEV-02"}
    dev1 = next(item for item in parsed.developer_comparisons if item.developer_id == "DEV-01")
    dev2 = next(item for item in parsed.developer_comparisons if item.developer_id == "DEV-02")
    assert dev1.total_events == 2
    assert dev1.coding_events == 2
    assert dev2.total_events == 1
    assert dev2.interruption_events == 1


def test_single_developer_filtering() -> None:
    """Filtering by developer_id restricts trends and comparisons to that developer."""
    ts = datetime(2026, 12, 20, 9, 0, 0, tzinfo=timezone.utc)
    activity_service.ingest_activity(_event("f1", developer_id="DEV-01", timestamp=ts))
    activity_service.ingest_activity(_event("f2", developer_id="DEV-02", timestamp=ts))

    resp = client.get("/api/v1/analytics/trends?developer_id=DEV-01")
    assert resp.status_code == 200
    parsed = HistoricalTrendsResponse.model_validate(resp.json())

    assert parsed.total_events == 1
    assert len(parsed.developer_comparisons) == 1
    assert parsed.developer_comparisons[0].developer_id == "DEV-01"


def test_date_range_filtering() -> None:
    """start_date and end_date filter events included in historical trends."""
    activity_service.ingest_activity(
        _event("r1", timestamp=datetime(2026, 12, 18, 9, 0, 0, tzinfo=timezone.utc))
    )
    activity_service.ingest_activity(
        _event("r2", timestamp=datetime(2026, 12, 20, 9, 0, 0, tzinfo=timezone.utc))
    )
    activity_service.ingest_activity(
        _event("r3", timestamp=datetime(2026, 12, 25, 9, 0, 0, tzinfo=timezone.utc))
    )

    resp = client.get(
        "/api/v1/analytics/trends?start_date=2026-12-19T00:00:00Z&end_date=2026-12-22T23:59:59Z"
    )
    assert resp.status_code == 200
    parsed = HistoricalTrendsResponse.model_validate(resp.json())

    assert parsed.total_events == 1
    assert parsed.trends[0].date == "2026-12-20"


def test_empty_dataset_returns_valid_response() -> None:
    """Empty repository returns has_data=False and empty trend lists."""
    resp = client.get("/api/v1/analytics/trends")
    assert resp.status_code == 200
    parsed = HistoricalTrendsResponse.model_validate(resp.json())

    assert parsed.has_data is False
    assert parsed.total_events == 0
    assert parsed.total_buckets == 0
    assert parsed.trends == []
    assert parsed.daily_trends == []
    assert parsed.developer_comparisons == []
    assert parsed.focus_session_frequency_change is None


def test_duplicate_event_rejected_and_not_double_counted() -> None:
    """Duplicate event_id submission returns 409 Conflict and is not double-counted."""
    payload = {
        "event_id": "dup-1",
        "developer_id": "DEV-01",
        "source": "vscode",
        "event_type": "active_coding",
        "timestamp": "2026-12-20T09:00:00Z",
        "application": "VS Code",
        "activity_details": {"duration_sec": 300, "category": "deep_work"},
    }
    first = client.post("/api/v1/activities", json=payload)
    assert first.status_code == 201
    second = client.post("/api/v1/activities", json=payload)
    assert second.status_code == 409

    resp = client.get("/api/v1/analytics/trends")
    assert resp.status_code == 200
    parsed = HistoricalTrendsResponse.model_validate(resp.json())
    assert parsed.total_events == 1


def test_idle_events_excluded_from_coding_and_focus() -> None:
    """Idle events are counted in total_events but excluded from coding_events and focus."""
    ts = datetime(2026, 12, 20, 9, 0, 0, tzinfo=timezone.utc)
    activity_service.ingest_activity(
        _event("idle-1", event_type="idle", category="idle", timestamp=ts, duration_sec=900)
    )

    resp = client.get("/api/v1/analytics/trends")
    assert resp.status_code == 200
    parsed = HistoricalTrendsResponse.model_validate(resp.json())

    assert parsed.total_events == 1
    assert parsed.trends[0].coding_events == 0
    assert parsed.trends[0].focus_sessions == 0
    assert parsed.trends[0].active_coding_duration_seconds == 0


def test_communication_vs_interruption_classification() -> None:
    """Communication events without interruption flag are not counted as interruptions."""
    ts = datetime(2026, 12, 20, 9, 0, 0, tzinfo=timezone.utc)
    activity_service.ingest_activity(
        _event(
            "comm-1",
            source=ActivitySource.SLACK,
            event_type="slack_message_thread",
            category="communication",
            is_interruption=False,
            timestamp=ts,
        )
    )
    activity_service.ingest_activity(
        _event(
            "int-1",
            source=ActivitySource.SLACK,
            event_type="interruption",
            category="interruption",
            is_interruption=True,
            timestamp=ts + timedelta(minutes=5),
        )
    )

    resp = client.get("/api/v1/analytics/trends")
    assert resp.status_code == 200
    parsed = HistoricalTrendsResponse.model_validate(resp.json())

    bucket = parsed.trends[0]
    assert bucket.communication_events == 1
    assert bucket.interruption_events == 1


def test_context_switching_trend_consistency() -> None:
    """Category transitions within a bucket produce consistent switches and heuristic tax."""
    ts = datetime(2026, 12, 20, 9, 0, 0, tzinfo=timezone.utc)
    activity_service.ingest_activity(
        _event("cs-1", timestamp=ts, category="deep_work", duration_sec=1800)
    )
    activity_service.ingest_activity(
        _event(
            "cs-2",
            source=ActivitySource.SLACK,
            event_type="slack_message_thread",
            timestamp=ts + timedelta(minutes=30),
            category="communication",
            duration_sec=600,
        )
    )
    activity_service.ingest_activity(
        _event("cs-3", timestamp=ts + timedelta(minutes=45), category="deep_work", duration_sec=1200)
    )

    resp = client.get("/api/v1/analytics/trends")
    assert resp.status_code == 200
    parsed = HistoricalTrendsResponse.model_validate(resp.json())

    bucket = parsed.trends[0]
    assert bucket.context_switches >= 2
    assert bucket.context_switches_per_hour >= 0.0
    assert bucket.estimated_switch_tax_seconds >= 0


def test_timezone_aware_timestamps_normalized_to_utc_bucket() -> None:
    """Timestamps with +05:30 offset are grouped by their UTC date."""
    ist = timezone(timedelta(hours=5, minutes=30))
    ts_ist = datetime(2026, 12, 21, 2, 0, 0, tzinfo=ist)
    activity_service.ingest_activity(_event("tz-1", timestamp=ts_ist))

    resp = client.get("/api/v1/analytics/trends")
    assert resp.status_code == 200
    parsed = HistoricalTrendsResponse.model_validate(resp.json())

    assert parsed.trends[0].date == "2026-12-20"


def test_inverted_date_range_returns_422() -> None:
    """start_date after end_date is rejected with HTTP 422."""
    resp = client.get(
        "/api/v1/analytics/trends?start_date=2026-12-25T00:00:00Z&end_date=2026-12-20T00:00:00Z"
    )
    assert resp.status_code == 422


def test_focus_session_frequency_change_across_buckets() -> None:
    """focus_session_frequency_change reflects difference between first and last bucket."""
    day1 = datetime(2026, 12, 20, 9, 0, 0, tzinfo=timezone.utc)
    day2 = datetime(2026, 12, 21, 9, 0, 0, tzinfo=timezone.utc)

    activity_service.ingest_activity(_event("fc-1", timestamp=day1, duration_sec=600))
    activity_service.ingest_activity(_event("fc-2", timestamp=day2, duration_sec=600))
    activity_service.ingest_activity(
        _event("fc-3", timestamp=day2 + timedelta(hours=2), duration_sec=600)
    )

    resp = client.get("/api/v1/analytics/trends")
    assert resp.status_code == 200
    parsed = HistoricalTrendsResponse.model_validate(resp.json())

    assert parsed.trends[0].focus_sessions == 1
    assert parsed.trends[1].focus_sessions == 2
    assert parsed.focus_session_frequency_change == 1.0


def test_limit_parameter_bounds_and_truncation() -> None:
    """limit truncates returned buckets and rejects invalid bounds."""
    for idx in range(3):
        ts = datetime(2026, 12, 20 + idx, 9, 0, 0, tzinfo=timezone.utc)
        activity_service.ingest_activity(_event(f"lim-{idx}", timestamp=ts))

    resp = client.get("/api/v1/analytics/trends?limit=2")
    assert resp.status_code == 200
    parsed = HistoricalTrendsResponse.model_validate(resp.json())
    assert len(parsed.trends) == 2
    assert parsed.total_buckets == 2

    bad = client.get("/api/v1/analytics/trends?limit=0")
    assert bad.status_code == 422
