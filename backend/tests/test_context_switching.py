"""Tests for standardized Context-Switching Analytics and metric reliability."""

from datetime import datetime, timezone

from fastapi.testclient import TestClient
import pytest

from app.main import app
from app.models.activity import ActivitySource, DeveloperActivityEvent
from app.services.activity_service import activity_service
from app.services.analytics_service import AnalyticsService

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
    category: str | None = "deep_work",
    context_tag: str | None = "CS-101",
    is_interruption: bool | None = False,
) -> DeveloperActivityEvent:
    details: dict[str, object] = {"duration_sec": 300}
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
        timestamp=timestamp or datetime(2026, 12, 31, 9, 0, 0, tzinfo=timezone.utc),
        application="App",
        activity_details=details,
    )


def test_same_category_and_source_change_without_category_change() -> None:
    """Source changes with identical category increment source_switches, not category_switches."""
    activity_service.ingest_activity(
        _event(
            "e1",
            source=ActivitySource.VSCODE,
            timestamp=datetime(2026, 12, 31, 9, 0, 0, tzinfo=timezone.utc),
            category="deep_work",
        )
    )
    activity_service.ingest_activity(
        _event(
            "e2",
            source=ActivitySource.GITHUB,
            event_type="git_commit",
            timestamp=datetime(2026, 12, 31, 9, 30, 0, tzinfo=timezone.utc),
            category="deep_work",
        )
    )

    body = client.get("/api/v1/analytics/context-switching").json()
    assert body["observed_category_switches"] == 0
    assert body["total_context_switches"] == 0
    assert body["observed_source_switches"] == 1
    assert body["estimated_switch_tax_seconds"] == 0


def test_category_change_without_source_change() -> None:
    """Category changes on the same source increment category_switches and estimated tax."""
    activity_service.ingest_activity(
        _event(
            "e1",
            source=ActivitySource.GITHUB,
            event_type="git_commit",
            timestamp=datetime(2026, 12, 31, 9, 0, 0, tzinfo=timezone.utc),
            category="deep_work",
        )
    )
    activity_service.ingest_activity(
        _event(
            "e2",
            source=ActivitySource.GITHUB,
            event_type="pr_review",
            timestamp=datetime(2026, 12, 31, 10, 0, 0, tzinfo=timezone.utc),
            category="code_review",
            is_interruption=True,
        )
    )

    body = client.get("/api/v1/analytics/context-switching").json()
    assert body["observed_category_switches"] == 1
    assert body["observed_source_switches"] == 0
    assert body["context_switches_per_hour"] == 1.0
    assert body["estimated_switch_tax_seconds"] == 300
    assert body["estimated_switch_tax_minutes"] == 5.0
    assert body["category_switch_distribution"] == {"code_review": 1}


def test_missing_context_duplicate_timestamps_and_zero_duration_period() -> None:
    """Missing category/context_tag and identical timestamps should not divide by zero."""
    e_b = _event(
        "evt-b",
        source=ActivitySource.SLACK,
        event_type="slack_message_thread",
        timestamp=datetime(2026, 12, 31, 9, 0, 0, tzinfo=timezone.utc),
        category=None,
        context_tag=None,
        is_interruption=False,
    )
    e_a = _event(
        "evt-a",
        source=ActivitySource.VSCODE,
        timestamp=datetime(2026, 12, 31, 9, 0, 0, tzinfo=timezone.utc),
        category="deep_work",
        context_tag=None,
    )

    class _OutOfOrderRepo:
        storage_mode = "mock"

        def list_events(self, **_kwargs: object) -> list[DeveloperActivityEvent]:
            return [e_b, e_a]

    res = AnalyticsService(repository=_OutOfOrderRepo()).get_context_switching_analytics()  # type: ignore[arg-type]
    assert res.total_events == 2
    assert res.observed_source_switches == 1
    assert res.observed_category_switches == 0
    assert res.observed_context_tag_switches == 0
    assert res.context_switches_per_hour == 0.0


def test_idle_events_excluded_and_communication_handled_cleanly() -> None:
    """Idle events must not count as eligible context switches."""
    activity_service.ingest_activity(
        _event(
            "c1",
            source=ActivitySource.VSCODE,
            timestamp=datetime(2026, 12, 31, 9, 0, 0, tzinfo=timezone.utc),
            category="deep_work",
        )
    )
    activity_service.ingest_activity(
        _event(
            "c-idle",
            source=ActivitySource.VSCODE,
            event_type="idle_period",
            timestamp=datetime(2026, 12, 31, 9, 10, 0, tzinfo=timezone.utc),
            category="idle",
        )
    )
    activity_service.ingest_activity(
        _event(
            "c2",
            source=ActivitySource.SLACK,
            event_type="slack_message_thread",
            timestamp=datetime(2026, 12, 31, 9, 20, 0, tzinfo=timezone.utc),
            category="communication",
            is_interruption=False,
        )
    )

    body = client.get("/api/v1/analytics/context-switching").json()
    assert body["total_events"] == 3
    assert body["eligible_events"] == 2
    assert body["observed_category_switches"] == 1
    assert body["observed_source_switches"] == 1
    assert body["category_switch_distribution"] == {"communication": 1}


def test_multiple_developers_date_filtering_and_empty_dataset() -> None:
    """Transitions never mix across developers; date filters and empty datasets work cleanly."""
    empty = client.get("/api/v1/analytics/context-switching").json()
    assert empty["has_data"] is False
    assert empty["total_context_switches"] == 0
    assert empty["context_switches_per_hour"] == 0.0

    # DEV-01: 1 switch on Dec 31
    activity_service.ingest_activity(
        _event("d1-1", "DEV-01", timestamp=datetime(2026, 12, 31, 9, 0, 0, tzinfo=timezone.utc), category="deep_work")
    )
    activity_service.ingest_activity(
        _event("d1-2", "DEV-01", source=ActivitySource.SLACK, timestamp=datetime(2026, 12, 31, 10, 0, 0, tzinfo=timezone.utc), category="communication")
    )
    # DEV-02: 0 switches on Dec 30
    activity_service.ingest_activity(
        _event("d2-1", "DEV-02", timestamp=datetime(2026, 12, 30, 9, 0, 0, tzinfo=timezone.utc), category="deep_work")
    )

    all_res = client.get("/api/v1/analytics/context-switching").json()
    assert all_res["switches_by_developer"] == {"DEV-01": 1}
    assert len(all_res["daily_context_switches"]) == 2

    filtered = client.get(
        "/api/v1/analytics/context-switching",
        params={"start_date": "2026-12-31T00:00:00Z"},
    ).json()
    assert filtered["total_events"] == 2
    assert filtered["total_context_switches"] == 1
