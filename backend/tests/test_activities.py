"""Tests for developer activity ingestion and retrieval endpoints."""

from fastapi.testclient import TestClient
import pytest

from app.main import app
from app.services.activity_service import activity_service

client = TestClient(app)


@pytest.fixture(autouse=True)
def clear_session_activities() -> None:
    """Reset in-memory session storage before and after each test."""
    activity_service.clear()
    yield
    activity_service.clear()


def _valid_event_payload(**overrides: object) -> dict[str, object]:
    """Build a valid developer activity event payload with optional overrides."""
    payload: dict[str, object] = {
        "event_id": "evt-001",
        "developer_id": "dev-roshan",
        "source": "github",
        "event_type": "pull_request_opened",
        "timestamp": "2026-12-14T10:15:30Z",
        "application": "GitHub",
        "activity_details": {
            "repository": "RoshanLourdhu/CogniStream",
            "pr_number": 12,
        },
    }
    payload.update(overrides)
    return payload


def test_ingest_valid_activity_event() -> None:
    """POST /api/v1/activities should accept and return a valid event."""
    payload = _valid_event_payload()

    response = client.post("/api/v1/activities", json=payload)

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "accepted"
    assert body["event_id"] == "evt-001"
    assert body["storage_mode"] == "in-memory (session-only)"
    assert body["event"]["developer_id"] == "dev-roshan"
    assert body["event"]["source"] == "github"
    assert body["event"]["activity_details"]["pr_number"] == 12


@pytest.mark.parametrize("source", ["github", "slack", "jira", "vscode"])
def test_ingest_supports_all_configured_sources(source: str) -> None:
    """POST /api/v1/activities should accept every supported source."""
    payload = _valid_event_payload(event_id=f"evt-{source}", source=source)

    response = client.post("/api/v1/activities", json=payload)

    assert response.status_code == 201
    assert response.json()["event"]["source"] == source


def test_ingest_rejects_duplicate_event_id_and_does_not_store_twice() -> None:
    """POST /api/v1/activities should return 409 Conflict for duplicate event_id."""
    payload = _valid_event_payload(event_id="evt-dup-001")

    first_response = client.post("/api/v1/activities", json=payload)
    assert first_response.status_code == 201

    duplicate_response = client.post("/api/v1/activities", json=payload)
    assert duplicate_response.status_code == 409
    error_body = duplicate_response.json()
    assert error_body["error"]["code"] == "DUPLICATE_EVENT"
    assert "evt-dup-001" in error_body["error"]["message"]
    assert error_body["error"]["details"]["event_id"] == "evt-dup-001"

    list_response = client.get("/api/v1/activities")
    assert list_response.status_code == 200
    assert list_response.json()["count"] == 1


@pytest.mark.parametrize("empty_event_id", ["", "   "])
def test_ingest_rejects_empty_event_id(empty_event_id: str) -> None:
    """POST /api/v1/activities should reject empty or whitespace-only event_id."""
    payload = _valid_event_payload(event_id=empty_event_id)

    response = client.post("/api/v1/activities", json=payload)

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert any("event_id" in item["field"] for item in body["error"]["details"])


@pytest.mark.parametrize("empty_developer_id", ["", "   "])
def test_ingest_rejects_empty_developer_id(empty_developer_id: str) -> None:
    """POST /api/v1/activities should reject empty or whitespace-only developer_id."""
    payload = _valid_event_payload(developer_id=empty_developer_id)

    response = client.post("/api/v1/activities", json=payload)

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert any("developer_id" in item["field"] for item in body["error"]["details"])


def test_ingest_rejects_invalid_source() -> None:
    """POST /api/v1/activities should reject unsupported activity sources."""
    payload = _valid_event_payload(source="bitbucket")

    response = client.post("/api/v1/activities", json=payload)

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    detail = body["detail"]
    assert any("source" in err["loc"] for err in detail)


def test_ingest_rejects_missing_required_fields() -> None:
    """POST /api/v1/activities should reject payloads missing required fields."""
    payload = _valid_event_payload()
    del payload["developer_id"]
    del payload["event_type"]

    response = client.post("/api/v1/activities", json=payload)

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    missing_fields = {err["loc"][-1] for err in body["detail"]}
    assert {"developer_id", "event_type"}.issubset(missing_fields)


@pytest.mark.parametrize(
    "bad_timestamp",
    ["not-a-timestamp", "", "   ", 1734171330, None],
)
def test_ingest_rejects_invalid_timestamp(bad_timestamp: object) -> None:
    """POST /api/v1/activities should reject invalid timestamp formats."""
    payload = _valid_event_payload(timestamp=bad_timestamp)

    response = client.post("/api/v1/activities", json=payload)

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert any("timestamp" in err["loc"] for err in body["detail"])


@pytest.mark.parametrize(
    "bad_details",
    [
        "not-a-json-object",
        ["list", "is", "invalid"],
        None,
        {"": "blank-key"},
    ],
)
def test_ingest_rejects_invalid_activity_details(bad_details: object) -> None:
    """POST /api/v1/activities should reject non-object or malformed activity_details."""
    payload = _valid_event_payload(activity_details=bad_details)

    response = client.post("/api/v1/activities", json=payload)

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert any("activity_details" in item["field"] for item in body["error"]["details"])


def test_list_activities_returns_submitted_session_events() -> None:
    """GET /api/v1/activities should return multiple events submitted in the session."""
    empty_response = client.get("/api/v1/activities")
    assert empty_response.status_code == 200
    assert empty_response.json()["count"] == 0
    assert empty_response.json()["activities"] == []

    first_event = _valid_event_payload(event_id="evt-101", source="vscode")
    second_event = _valid_event_payload(event_id="evt-102", source="slack")
    third_event = _valid_event_payload(event_id="evt-103", source="jira")
    assert client.post("/api/v1/activities", json=first_event).status_code == 201
    assert client.post("/api/v1/activities", json=second_event).status_code == 201
    assert client.post("/api/v1/activities", json=third_event).status_code == 201

    list_response = client.get("/api/v1/activities")
    assert list_response.status_code == 200
    body = list_response.json()
    assert body["count"] == 3
    assert body["storage_mode"] == "in-memory (session-only)"
    assert [item["event_id"] for item in body["activities"]] == [
        "evt-101",
        "evt-102",
        "evt-103",
    ]


def test_unexpected_service_error_returns_safe_500_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Unhandled service errors should return a structured 500 without internal details."""

    def _boom(_event: object) -> None:
        raise RuntimeError("sensitive internal database detail")

    monkeypatch.setattr(activity_service, "ingest_activity", _boom)
    safe_client = TestClient(app, raise_server_exceptions=False)

    response = safe_client.post("/api/v1/activities", json=_valid_event_payload())

    assert response.status_code == 500
    body = response.json()
    assert body["error"]["code"] == "INTERNAL_SERVER_ERROR"
    assert "sensitive internal database detail" not in body["error"]["message"]
