"""Tests for Sam's simulator event normalization, client, and service integration."""

from fastapi.testclient import TestClient
import httpx
import pytest

from app.core.exceptions import DuplicateActivityError
from app.main import app
from app.models.activity import ActivitySource
from app.services.activity_service import activity_service
from app.services.event_normalizer import (
    EventNormalizationError,
    normalize_simulator_event,
)
from app.services.simulator_client import SimulatorClient, SimulatorClientError

client = TestClient(app)


@pytest.fixture(autouse=True)
def clear_session_activities() -> None:
    """Reset in-memory session storage before and after each test."""
    activity_service.clear()
    yield
    activity_service.clear()


def _sample_github_event(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "event_id": "f7a97434-721a-4ab1-a4cb-353f1016dbd7",
        "developer_id": "DEV-01",
        "developer_name": "Arjun Mehta",
        "timestamp": "2026-12-14T11:10:54Z",
        "duration_sec": 380,
        "source": "github",
        "event_type": "pr_review",
        "category": "code_review",
        "is_interruption": True,
        "context_tag": "PR-47",
        "metadata": {
            "repo": "RoshanLourdhu/CogniStream",
            "comments_left": 3,
            "approved": False,
        },
    }
    payload.update(overrides)
    return payload


def _sample_slack_event() -> dict[str, object]:
    return {
        "event_id": "5b1ca3df-875c-4cca-bf66-23004b525359",
        "developer_id": "DEV-01",
        "developer_name": "Arjun Mehta",
        "timestamp": "2026-12-14T09:20:00Z",
        "duration_sec": 174,
        "source": "slack",
        "event_type": "slack_message_thread",
        "category": "communication",
        "is_interruption": True,
        "context_tag": "#backend-alerts",
        "metadata": {
            "channel": "#backend-alerts",
            "is_dm": False,
            "messages_sent": 5,
        },
    }


def _sample_jira_event() -> dict[str, object]:
    return {
        "event_id": "ef9f437e-b7bb-46d1-a308-ae502a9ee947",
        "developer_id": "DEV-03",
        "developer_name": "Karthik Rao",
        "timestamp": "2026-12-14T09:01:00Z",
        "duration_sec": 377,
        "source": "jira",
        "event_type": "issue_status_update",
        "category": "task_management",
        "is_interruption": True,
        "context_tag": "CS-105",
        "metadata": {
            "ticket_key": "CS-105",
            "transition": "In Progress -> Review",
            "context_switched": True,
        },
    }


def _sample_vscode_event() -> dict[str, object]:
    return {
        "event_id": "5917c9dd-ccee-4bcb-bcdb-2d9d78aa59c3",
        "developer_id": "DEV-03",
        "developer_name": "Karthik Rao",
        "timestamp": "2026-12-14T09:08:31Z",
        "duration_sec": 1528,
        "source": "vscode_activitywatch",
        "event_type": "active_coding",
        "category": "deep_work",
        "is_interruption": False,
        "context_tag": "CS-105",
        "metadata": {
            "file_name": "clickhouse_loader.py",
            "language": "python",
            "keystrokes": 663,
            "lines_modified": 16,
        },
    }


def test_normalize_github_activity() -> None:
    """GitHub simulator event should normalize cleanly to DeveloperActivityEvent."""
    normalized = normalize_simulator_event(_sample_github_event())

    assert normalized.event_id == "f7a97434-721a-4ab1-a4cb-353f1016dbd7"
    assert normalized.developer_id == "DEV-01"
    assert normalized.source == ActivitySource.GITHUB
    assert normalized.application == "GitHub"
    assert normalized.event_type == "pr_review"


def test_normalize_slack_activity() -> None:
    """Slack simulator event should normalize cleanly."""
    normalized = normalize_simulator_event(_sample_slack_event())

    assert normalized.source == ActivitySource.SLACK
    assert normalized.application == "Slack"
    assert normalized.activity_details["channel"] == "#backend-alerts"
    assert normalized.activity_details["messages_sent"] == 5


def test_normalize_jira_activity() -> None:
    """Jira simulator event should normalize cleanly."""
    normalized = normalize_simulator_event(_sample_jira_event())

    assert normalized.source == ActivitySource.JIRA
    assert normalized.application == "Jira"
    assert normalized.activity_details["ticket_key"] == "CS-105"
    assert normalized.activity_details["context_switched"] is True


def test_normalize_vscode_activitywatch_source() -> None:
    """vscode_activitywatch should map to vscode while preserving raw_source."""
    normalized = normalize_simulator_event(_sample_vscode_event())

    assert normalized.source == ActivitySource.VSCODE
    assert normalized.application == "VS Code"
    assert normalized.activity_details["raw_source"] == "vscode_activitywatch"


def test_preserves_metadata_duration_and_interruption_fields() -> None:
    """Metadata, duration_sec, category, is_interruption, context_tag, and developer_name are preserved."""
    normalized = normalize_simulator_event(_sample_vscode_event())

    details = normalized.activity_details
    assert details["file_name"] == "clickhouse_loader.py"
    assert details["keystrokes"] == 663
    assert details["duration_sec"] == 1528
    assert details["category"] == "deep_work"
    assert details["is_interruption"] is False
    assert details["context_tag"] == "CS-105"
    assert details["developer_name"] == "Karthik Rao"


@pytest.mark.parametrize(
    "overrides",
    [
        {"event_id": ""},
        {"event_id": "   "},
        {"developer_id": ""},
        {"developer_id": None},
    ],
)
def test_normalize_rejects_invalid_or_missing_identifiers(
    overrides: dict[str, object],
) -> None:
    """Normalization should fail when event_id or developer_id is missing or blank."""
    raw = _sample_github_event(**overrides)

    with pytest.raises(EventNormalizationError):
        normalize_simulator_event(raw)


@pytest.mark.parametrize("bad_timestamp", ["not-a-timestamp", "", 1734171330, None])
def test_normalize_rejects_invalid_timestamps(bad_timestamp: object) -> None:
    """Normalization should reject invalid or missing timestamps."""
    raw = _sample_github_event(timestamp=bad_timestamp)

    with pytest.raises(EventNormalizationError):
        normalize_simulator_event(raw)


def test_duplicate_event_detection_after_normalization() -> None:
    """Ingesting the same simulator event twice should raise DuplicateActivityError."""
    raw = _sample_vscode_event()

    first = activity_service.ingest_simulator_event(raw)
    assert first.status == "accepted"
    assert first.event_id == raw["event_id"]

    with pytest.raises(DuplicateActivityError):
        activity_service.ingest_simulator_event(raw)

    assert activity_service.list_activities().count == 1


def test_simulator_client_parses_valid_events_and_ingests_batch() -> None:
    """SimulatorClient should parse /events and /events/{source} and feed ActivityService."""
    sample_events = [
        _sample_github_event(),
        _sample_vscode_event(),
        _sample_github_event(),  # intentional duplicate to verify batch deduplication
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/events":
            return httpx.Response(
                200,
                json={"count": len(sample_events), "events": sample_events},
            )
        if request.url.path == "/events/vscode":
            vscode_only = [_sample_vscode_event()]
            return httpx.Response(
                200,
                json={"source": "vscode_activitywatch", "count": 1, "events": vscode_only},
            )
        return httpx.Response(404, json={"detail": "Not found"})

    sim_client = SimulatorClient(
        base_url="http://simulator.local",
        transport=httpx.MockTransport(handler),
    )

    events = sim_client.fetch_events(days=1, seed=42)
    assert len(events) == 3

    summary = activity_service.ingest_simulator_batch(events)
    assert summary["total"] == 3
    assert summary["ingested_count"] == 2
    assert summary["duplicate_count"] == 1
    assert summary["failed_count"] == 0

    vscode_events = sim_client.fetch_events_by_source("vscode")
    assert len(vscode_events) == 1
    assert vscode_events[0]["source"] == "vscode_activitywatch"

    # Normalized events are visible through the existing GET /api/v1/activities endpoint
    api_list = client.get("/api/v1/activities")
    assert api_list.status_code == 200
    assert api_list.json()["count"] == 2


@pytest.mark.parametrize(
    "mock_response",
    [
        httpx.Response(500, json={"detail": "Simulator crashed"}),
        httpx.Response(200, content=b"not-valid-json"),
        httpx.Response(200, json={"unexpected": []}),
        httpx.Response(200, json={"events": ["not-a-dict"]}),
    ],
)
def test_simulator_client_handles_invalid_responses(
    mock_response: httpx.Response,
) -> None:
    """SimulatorClient should raise SimulatorClientError on HTTP or payload failures."""
    sim_client = SimulatorClient(
        base_url="http://simulator.local",
        transport=httpx.MockTransport(lambda _req: mock_response),
    )

    with pytest.raises(SimulatorClientError):
        sim_client.fetch_events()


def test_simulator_client_handles_timeout() -> None:
    """SimulatorClient should convert httpx timeouts into SimulatorClientError."""

    def timeout_handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    sim_client = SimulatorClient(
        base_url="http://simulator.local",
        transport=httpx.MockTransport(timeout_handler),
    )

    with pytest.raises(SimulatorClientError, match="timed out"):
        sim_client.fetch_events()
