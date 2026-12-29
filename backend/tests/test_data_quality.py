"""Tests for the Activity Data Quality Engine and GET /api/v1/analytics/data-quality."""

from datetime import datetime, timezone

from fastapi.testclient import TestClient
import pytest

from app.db.clickhouse import DatabaseConnectionError
from app.main import app
from app.models.activity import DeveloperActivityEvent
from app.services.activity_service import activity_service
from app.services.data_quality_service import DataQualityService

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_store() -> None:
    """Ensure clean repository state before and after each test."""
    activity_service.clear()
    yield
    activity_service.clear()


def _sam_event(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "event_id": "11111111-1111-4111-8111-111111111101",
        "developer_id": "DEV-01",
        "developer_name": "Arjun Mehta",
        "timestamp": "2026-12-29T09:00:00Z",
        "duration_sec": 600,
        "source": "vscode_activitywatch",
        "event_type": "active_coding",
        "category": "deep_work",
        "is_interruption": False,
        "context_tag": "CS-101",
        "metadata": {"file_name": "quality.py"},
    }
    payload.update(overrides)
    return payload


def test_quality_perfect_valid_events_and_non_mutation() -> None:
    """Valid timezone-aware events with metadata should score 100.0 without mutating inputs."""
    service = DataQualityService()
    ref_time = datetime(2026, 12, 29, 12, 0, 0, tzinfo=timezone.utc)
    ev1 = _sam_event(event_id="evt-q1", timestamp="2026-12-29T09:00:00Z")
    ev2 = _sam_event(event_id="evt-q2", timestamp="2026-12-29T09:20:00+00:00")
    snapshot = dict(ev1)

    report = service.assess_events([ev1, ev2], reference_time=ref_time)

    assert ev1 == snapshot
    assert report.has_data is True
    assert report.total_events == 2
    assert report.valid_events == 2
    assert report.invalid_events == 0
    assert report.warning_events == 0
    assert report.quality_score == 100.0
    assert report.breakdown.by_canonical_type == {"coding": 2}
    assert report.breakdown.by_source == {"vscode": 2}


def test_quality_hard_errors_missing_fields_bad_timestamp_and_source() -> None:
    """Missing required fields, invalid timestamps, and unsupported sources count as errors."""
    service = DataQualityService()
    ref_time = datetime(2026, 12, 29, 12, 0, 0, tzinfo=timezone.utc)

    events = [
        {
            "event_id": "",
            "developer_id": "DEV-01",
            "source": "github",
            "timestamp": "2026-12-29T09:00:00Z",
        },  # missing/blank fields with valid timestamp
        _sam_event(event_id="evt-bad-ts", timestamp="not-a-timestamp"),
        _sam_event(event_id="evt-bad-src", source="bitbucket"),
    ]

    report = service.assess_events(events, reference_time=ref_time)

    assert report.total_events == 3
    assert report.valid_events == 0
    assert report.invalid_events == 3
    assert report.invalid_timestamps == 1
    assert report.issue_counts["validation_error"] == 1
    assert report.issue_counts["invalid_timestamp"] == 1
    assert report.issue_counts["unsupported_source"] == 1
    assert report.quality_score == 0.0


def test_quality_warnings_future_naive_unknown_duplicate_missing_meta_and_unusual() -> None:
    """Unusual but valid events should produce warnings without being rejected."""
    service = DataQualityService()
    ref_time = datetime(2026, 12, 29, 10, 0, 0, tzinfo=timezone.utc)

    events = [
        # 1. Naive timestamp + unknown event_type
        _sam_event(
            event_id="evt-w1",
            timestamp="2026-12-29T09:00:00",
            event_type="custom_unusual_hook",
        ),
        # 2. Future timestamp (> 300s) + duplicate of evt-w1
        _sam_event(
            event_id="evt-w1",
            timestamp="2026-12-29T10:15:00Z",
        ),
        # 3. Missing metadata (API style) + unusual duration (> 8h)
        {
            "event_id": "evt-w3",
            "developer_id": "DEV-02",
            "source": "vscode",
            "event_type": "active_coding",
            "timestamp": "2026-12-29T08:00:00Z",
            "application": "VS Code",
            "activity_details": {},
        },
        # 4. Idle marked as interruption + overlapping sequence for DEV-02
        _sam_event(
            event_id="evt-w4",
            developer_id="DEV-02",
            timestamp="2026-12-29T07:50:00Z",
            duration_sec=36000,  # > 8h
            event_type="idle_period",
            category="idle",
            is_interruption=True,
        ),
    ]

    report = service.assess_events(
        events,
        future_tolerance_seconds=300,
        reference_time=ref_time,
    )

    assert report.valid_events == 4
    assert report.invalid_events == 0
    assert report.duplicate_events == 1
    assert report.unknown_event_types == 1
    assert report.warning_events == 4
    assert report.issue_counts["naive_timestamp"] == 1
    assert report.issue_counts["future_timestamp"] == 1
    assert report.issue_counts["unknown_event_type"] == 1
    assert report.issue_counts["duplicate_event_id"] == 1
    assert report.issue_counts["missing_metadata"] == 1
    assert report.issue_counts["unusual_duration"] == 1
    assert report.issue_counts["idle_marked_as_interruption"] == 1
    assert report.issue_counts["overlapping_event_sequence"] == 1
    # valid_ratio=1.0, warning_penalty=min(0.5, 1.0*0.25)=0.25 -> 75.0
    assert report.quality_score == 75.0


def test_quality_empty_dataset_returns_null_score() -> None:
    """Empty datasets must return quality_score=None rather than inventing a score."""
    resp = client.get("/api/v1/analytics/data-quality")
    assert resp.status_code == 200
    body = resp.json()
    assert body["has_data"] is False
    assert body["total_events"] == 0
    assert body["quality_score"] is None


def test_data_quality_api_endpoint_filters_and_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """GET /api/v1/analytics/data-quality should assess stored events and handle errors."""
    assert (
        client.post(
            "/api/v1/activities",
            json={
                "event_id": "evt-api-q1",
                "developer_id": "DEV-01",
                "source": "vscode",
                "event_type": "active_coding",
                "timestamp": "2026-12-29T08:00:00Z",
                "application": "VS Code",
                "activity_details": {"duration_sec": 600},
            },
        ).status_code
        == 201
    )

    resp = client.get(
        "/api/v1/analytics/data-quality",
        params={"developer_id": "DEV-01", "source": "vscode"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["has_data"] is True
    assert body["total_events"] == 1
    assert body["valid_events"] == 1
    assert body["applied_filters"]["developer_id"] == "DEV-01"

    bad_range = client.get(
        "/api/v1/analytics/data-quality",
        params={
            "start_date": "2026-12-29T12:00:00Z",
            "end_date": "2026-12-29T08:00:00Z",
        },
    )
    assert bad_range.status_code == 422
    assert bad_range.json()["error"]["code"] == "INVALID_DATE_RANGE"

    def _boom(**_kwargs: object) -> list[DeveloperActivityEvent]:
        raise DatabaseConnectionError("DB down")

    monkeypatch.setattr(activity_service.repository, "list_events", _boom)
    safe_client = TestClient(app, raise_server_exceptions=False)
    assert safe_client.get("/api/v1/analytics/data-quality").status_code == 503
