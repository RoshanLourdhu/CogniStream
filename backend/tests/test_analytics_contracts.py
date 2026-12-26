"""Contract validation and OpenAPI schema tests for CogniStream Analytics APIs."""

from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest

from app.main import app
from app.models.analytics import (
    ActivitySummaryResponse,
    CodingSessionsAnalyticsResponse,
    ContextSwitchingAnalyticsResponse,
    DeveloperActivityAnalyticsResponse,
    FocusAnalyticsResponse,
    InterruptionAnalyticsResponse,
    ObservationPeriod,
)
from app.services.activity_service import activity_service

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_store() -> None:
    """Ensure clean repository state before and after each test."""
    activity_service.clear()
    yield
    activity_service.clear()


def _seed_events() -> None:
    events = [
        {
            "event_id": "evt-c1",
            "developer_id": "DEV-01",
            "source": "vscode",
            "event_type": "active_coding",
            "timestamp": "2026-12-26T09:00:00Z",
            "application": "VS Code",
            "activity_details": {"duration_sec": 900, "category": "deep_work", "is_interruption": False},
        },
        {
            "event_id": "evt-c2",
            "developer_id": "DEV-01",
            "source": "slack",
            "event_type": "slack_message_thread",
            "timestamp": "2026-12-26T09:20:00Z",
            "application": "Slack",
            "activity_details": {"duration_sec": 120, "category": "communication", "is_interruption": True},
        },
    ]
    for ev in events:
        assert client.post("/api/v1/activities", json=ev).status_code == 201


@pytest.mark.parametrize(
    ("path", "model_cls"),
    [
        ("/api/v1/analytics/summary", ActivitySummaryResponse),
        ("/api/v1/analytics/focus", FocusAnalyticsResponse),
        ("/api/v1/analytics/context-switching", ContextSwitchingAnalyticsResponse),
        ("/api/v1/analytics/interruptions", InterruptionAnalyticsResponse),
        ("/api/v1/analytics/sessions", CodingSessionsAnalyticsResponse),
    ],
)
def test_empty_dataset_responses_conform_to_pydantic_contracts(
    path: str,
    model_cls: type,
) -> None:
    """Empty datasets must return valid, predictable responses with has_data=False."""
    resp = client.get(path)
    assert resp.status_code == 200
    parsed = model_cls.model_validate(resp.json())
    assert parsed.has_data is False


def test_populated_responses_conform_to_contracts_and_applied_filters() -> None:
    """All 6 analytics endpoints should validate against Pydantic models and reflect filters."""
    _seed_events()
    params = {"developer_id": "DEV-01", "start_date": "2026-12-26T00:00:00Z"}

    summary = ActivitySummaryResponse.model_validate(
        client.get("/api/v1/analytics/summary", params=params).json()
    )
    assert summary.has_data is True
    assert summary.applied_filters.developer_id == "DEV-01"
    assert summary.applied_filters.start_date is not None

    dev = DeveloperActivityAnalyticsResponse.model_validate(
        client.get("/api/v1/analytics/developer/DEV-01", params={"limit": 1}).json()
    )
    assert dev.has_data is True
    assert len(dev.timeline) == 1

    focus = FocusAnalyticsResponse.model_validate(
        client.get("/api/v1/analytics/focus", params=params).json()
    )
    assert focus.has_data is True
    assert 0.0 <= focus.focus_ratio <= 1.0

    cs = ContextSwitchingAnalyticsResponse.model_validate(
        client.get("/api/v1/analytics/context-switching", params=params).json()
    )
    assert cs.has_data is True

    interruptions = InterruptionAnalyticsResponse.model_validate(
        client.get("/api/v1/analytics/interruptions", params=params).json()
    )
    assert interruptions.has_data is True
    assert 0.0 <= interruptions.interruption_percentage <= 100.0

    sessions = CodingSessionsAnalyticsResponse.model_validate(
        client.get("/api/v1/analytics/sessions", params=params).json()
    )
    assert sessions.has_data is True
    assert sessions.total_coding_sessions == 1


def test_invalid_query_parameters_and_model_constraints() -> None:
    """Query parameter bounds and Pydantic model constraints should reject invalid values."""
    assert client.get("/api/v1/analytics/sessions", params={"limit": 0}).status_code == 422
    assert client.get("/api/v1/analytics/summary", params={"developer_id": ""}).status_code == 422

    with pytest.raises(ValidationError):
        FocusAnalyticsResponse(
            has_data=True,
            total_events=1,
            focus_event_count=1,
            deep_work_duration_sec=10,
            deep_work_duration_minutes=0.17,
            avg_focus_session_minutes=0.17,
            focus_ratio=1.5,  # exceeds le=1.0
            note="invalid",
            storage_mode="in-memory",
        )

    with pytest.raises(ValidationError):
        ObservationPeriod(span_hours=-1.0)


def test_openapi_schema_includes_all_analytics_endpoints_and_models() -> None:
    """OpenAPI schema generation should succeed and include all 6 analytics routes."""
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    schema = resp.json()

    expected_paths = {
        "/api/v1/analytics/summary",
        "/api/v1/analytics/developer/{developer_id}",
        "/api/v1/analytics/focus",
        "/api/v1/analytics/context-switching",
        "/api/v1/analytics/interruptions",
        "/api/v1/analytics/sessions",
    }
    assert expected_paths.issubset(set(schema["paths"].keys()))
    assert "ActivitySummaryResponse" in schema["components"]["schemas"]
    assert "CodingSessionsAnalyticsResponse" in schema["components"]["schemas"]
