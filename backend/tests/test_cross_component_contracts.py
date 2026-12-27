"""Cross-component integration tests aligning Sam, Roshan, Nisha, and Navya contracts."""

from fastapi.testclient import TestClient
import pytest

from app.core.contracts import (
    METRIC_CONTRACT_NOTES,
    validate_analytics_response_contract,
    validate_simulator_event_contract,
)
from app.core.event_classification import CanonicalEventType
from app.models.activity import ActivitySource
from app.main import app
from app.services.activity_service import activity_service

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_store() -> None:
    """Clear repository before and after each test."""
    activity_service.clear()
    yield
    activity_service.clear()


def _sam_week2_sample_events() -> list[dict[str, object]]:
    """Representative fixtures matching origin/sam sample_events.json."""
    return [
        {
            "event_id": "11111111-1111-4111-8111-111111111101",
            "developer_id": "DEV-01",
            "developer_name": "Arjun Mehta",
            "timestamp": "2026-12-27T09:00:00Z",
            "duration_sec": 900,
            "source": "vscode_activitywatch",
            "event_type": "active_coding",
            "category": "deep_work",
            "is_interruption": False,
            "context_tag": "CS-101",
            "metadata": {"file_name": "analytics.py", "language": "python"},
        },
        {
            "event_id": "11111111-1111-4111-8111-111111111102",
            "developer_id": "DEV-01",
            "developer_name": "Arjun Mehta",
            "timestamp": "2026-12-27T09:16:00Z",
            "duration_sec": 180,
            "source": "vscode_activitywatch",
            "event_type": "idle_period",
            "category": "idle",
            "is_interruption": False,
            "context_tag": "CS-101",
            "metadata": {"paired_event_id": "11111111-1111-4111-8111-111111111101"},
        },
        {
            "event_id": "11111111-1111-4111-8111-111111111103",
            "developer_id": "DEV-01",
            "developer_name": "Arjun Mehta",
            "timestamp": "2026-12-27T09:20:00Z",
            "duration_sec": 120,
            "source": "slack",
            "event_type": "slack_message_thread",
            "category": "communication",
            "is_interruption": False,
            "context_tag": "#engineering",
            "metadata": None,
        },
        {
            "event_id": "11111111-1111-4111-8111-111111111104",
            "developer_id": "DEV-01",
            "developer_name": "Arjun Mehta",
            "timestamp": "2026-12-27T09:25:00Z",
            "duration_sec": 240,
            "source": "github",
            "event_type": "pr_review",
            "category": "code_review",
            "is_interruption": True,
            "context_tag": "PR-88",
            "metadata": {"repo": "RoshanLourdhu/CogniStream"},
        },
        {
            "event_id": "11111111-1111-4111-8111-111111111105",
            "developer_id": "DEV-01",
            "developer_name": "Arjun Mehta",
            "timestamp": "2026-12-27T09:30:00Z",
            "duration_sec": 60,
            "source": "jira",
            "event_type": "issue_blocker_flagged",
            "category": "task_management",
            "is_interruption": True,
            "context_tag": "CS-101",
        },
        {
            "event_id": "11111111-1111-4111-8111-111111111106",
            "developer_id": "DEV-01",
            "developer_name": "Arjun Mehta",
            "timestamp": "2026-12-27T09:35:00+05:30",
            "duration_sec": 60,
            "source": "github",
            "event_type": "custom_experimental_hook",
            "category": "other",
            "is_interruption": False,
            "context_tag": "CS-101",
        },
    ]


def test_sam_simulator_events_validate_normalize_and_classify() -> None:
    """All Sam event types, unknown types, missing metadata, and timezones validate cleanly."""
    events = _sam_week2_sample_events()
    expected_canonical = [
        CanonicalEventType.CODING,
        CanonicalEventType.IDLE,
        CanonicalEventType.COMMUNICATION,
        CanonicalEventType.PULL_REQUEST,
        CanonicalEventType.BLOCKER,
        CanonicalEventType.OTHER,
    ]

    for raw, exp_canon in zip(events, expected_canonical):
        normalized, canonical = validate_simulator_event_contract(raw)
        assert canonical == exp_canon
        assert normalized.event_type == raw["event_type"]
        if raw["source"] == "vscode_activitywatch":
            assert normalized.source == ActivitySource.VSCODE
            assert normalized.activity_details["raw_source"] == "vscode_activitywatch"


def test_end_to_end_simulator_to_frontend_analytics_contracts() -> None:
    """Ingesting Sam events produces analytics payloads matching Navya's frontend expectations."""
    summary_ingest = activity_service.ingest_simulator_batch(_sam_week2_sample_events())
    assert summary_ingest["ingested_count"] == 6
    assert summary_ingest["failed_count"] == 0

    date_params = {
        "start_date": "2026-12-27T00:00:00.000Z",
        "end_date": "2026-12-27T23:59:59.999Z",
    }

    summary = client.get("/api/v1/analytics/summary", params=date_params).json()
    dev = client.get("/api/v1/analytics/developer/DEV-01", params=date_params).json()
    focus = client.get("/api/v1/analytics/focus", params=date_params).json()
    cs = client.get("/api/v1/analytics/context-switching", params=date_params).json()
    interruptions = client.get("/api/v1/analytics/interruptions", params=date_params).json()
    sessions = client.get("/api/v1/analytics/sessions", params=date_params).json()

    # Validate against backend Pydantic contracts
    validate_analytics_response_contract("summary", summary)
    validate_analytics_response_contract("developer", dev)
    validate_analytics_response_contract("focus", focus)
    validate_analytics_response_contract("context-switching", cs)
    validate_analytics_response_contract("interruptions", interruptions)
    validate_analytics_response_contract("sessions", sessions)

    # Verify fields consumed by Navya's analyticsAdapter.js
    assert summary["total_events"] == 6
    assert "DEV-01" in summary["active_developers"]
    assert set(summary["events_by_source"].keys()).issubset({"github", "slack", "jira", "vscode"})

    assert len(dev["timeline"]) == 6
    assert focus["deep_work_duration_minutes"] == 15.0  # only active_coding (900s)
    assert isinstance(focus["pending_metrics"], list)
    assert cs["observed_source_switches"] >= 1

    # Slack event had is_interruption=False, so only pr_review and issue_blocker_flagged count
    assert interruptions["interruption_count"] == 2
    assert interruptions["interruptions_by_source"] == {"github": 1, "jira": 1}

    # Idle period is NOT counted as active coding duration
    assert sessions["total_coding_sessions"] == 1
    assert sessions["total_coding_duration_seconds"] == 900
    assert sessions["sessions"][0]["elapsed_span_seconds"] >= sessions["sessions"][0]["duration_seconds"]


def test_empty_analytics_responses_match_contracts() -> None:
    """Empty repository analytics responses validate cleanly against all contracts."""
    for key, path in [
        ("summary", "/api/v1/analytics/summary"),
        ("focus", "/api/v1/analytics/focus"),
        ("context-switching", "/api/v1/analytics/context-switching"),
        ("interruptions", "/api/v1/analytics/interruptions"),
        ("sessions", "/api/v1/analytics/sessions"),
    ]:
        payload = client.get(path).json()
        parsed = validate_analytics_response_contract(key, payload)
        assert parsed.has_data is False  # type: ignore[attr-defined]

    assert "coding_classification" in METRIC_CONTRACT_NOTES
