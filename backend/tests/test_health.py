"""Tests for the liveness and database readiness endpoints."""

from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.api.routes.health import get_clickhouse_manager
from app.core.config import Settings
from app.db.clickhouse import ClickHouseConnectionManager, DatabaseConnectionError
from app.main import app

client = TestClient(app)


def test_health_check_returns_healthy_status() -> None:
    """GET /health should return 200 with service metadata."""
    response = client.get("/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "healthy"
    assert payload["service"] == "CogniStream"
    assert payload["version"] == "1.0.0"
    assert "environment" in payload
    assert "timestamp" in payload


def test_readiness_in_memory_backend_returns_200_without_clickhouse_call() -> None:
    """GET /health/ready should return 200 in_memory without attempting ClickHouse ping."""
    manager = MagicMock(spec=ClickHouseConnectionManager)
    manager.enabled = False
    app.dependency_overrides[get_clickhouse_manager] = lambda: manager

    try:
        response = client.get("/health/ready")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ready"
    assert payload["service"] == "CogniStream"
    assert payload["database"]["backend"] == "in_memory"
    assert payload["database"]["status"] == "ready"
    assert payload["database"]["enabled"] is False
    manager.connect.assert_not_called()
    manager.ping.assert_not_called()


def test_readiness_clickhouse_connected_returns_200() -> None:
    """GET /health/ready should return 200 when ClickHouse ping succeeds."""
    manager = MagicMock(spec=ClickHouseConnectionManager)
    manager.enabled = True
    manager.ping.return_value = True
    manager.health_status.return_value = {
        "enabled": True,
        "connected": True,
        "database": "cognistream",
        "table": "activity_events",
    }
    app.dependency_overrides[get_clickhouse_manager] = lambda: manager

    try:
        response = client.get("/health/ready")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ready"
    assert payload["database"]["backend"] == "clickhouse"
    assert payload["database"]["status"] == "connected"
    assert payload["database"]["database"] == "cognistream"
    assert payload["database"]["table"] == "activity_events"
    manager.ping.assert_called_once_with()


def test_readiness_clickhouse_ping_false_returns_503() -> None:
    """GET /health/ready should return 503 when ClickHouse ping returns False."""
    manager = MagicMock(spec=ClickHouseConnectionManager)
    manager.enabled = True
    manager.ping.return_value = False
    app.dependency_overrides[get_clickhouse_manager] = lambda: manager

    try:
        response = client.get("/health/ready")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    payload = response.json()
    assert payload["status"] == "not_ready"
    assert payload["database"]["backend"] == "clickhouse"
    assert payload["database"]["status"] == "unavailable"


def test_readiness_clickhouse_exception_returns_503_without_leaking_secrets() -> None:
    """GET /health/ready should return 503 and strip sensitive connection details."""
    manager = MagicMock(spec=ClickHouseConnectionManager)
    manager.enabled = True
    manager.ping.side_effect = DatabaseConnectionError(
        "Failed to connect to clickhouse://admin:super_secret_pw@db.internal:8123"
    )
    app.dependency_overrides[get_clickhouse_manager] = lambda: manager

    try:
        response = client.get("/health/ready")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    body_text = response.text
    assert "super_secret_pw" not in body_text
    assert "db.internal" not in body_text
    assert "admin" not in body_text
    payload = response.json()
    assert payload["status"] == "not_ready"
    assert payload["database"]["backend"] == "clickhouse"
    assert payload["database"]["status"] == "unavailable"


def test_liveness_remains_200_when_clickhouse_is_unavailable() -> None:
    """GET /health must remain 200 even when ClickHouse readiness fails."""
    manager = MagicMock(spec=ClickHouseConnectionManager)
    manager.enabled = True
    manager.ping.side_effect = RuntimeError("ClickHouse down")
    app.dependency_overrides[get_clickhouse_manager] = lambda: manager

    try:
        live_resp = client.get("/health")
        ready_resp = client.get("/health/ready")
    finally:
        app.dependency_overrides.clear()

    assert live_resp.status_code == 200
    assert live_resp.json()["status"] == "healthy"
    assert ready_resp.status_code == 503


def test_connection_manager_ping_disabled_and_reuses_client() -> None:
    """ClickHouseConnectionManager.ping() skips when disabled and reuses existing client."""
    disabled_mgr = ClickHouseConnectionManager(Settings(clickhouse_enabled=False))
    assert disabled_mgr.ping() is False

    enabled_mgr = ClickHouseConnectionManager(Settings(clickhouse_enabled=True))
    fake_client = MagicMock()
    fake_client.ping.return_value = True
    enabled_mgr._client = fake_client

    assert enabled_mgr.ping() is True
    fake_client.ping.assert_called_once_with()
