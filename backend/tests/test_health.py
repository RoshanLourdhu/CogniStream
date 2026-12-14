"""Tests for the health check endpoint."""

from fastapi.testclient import TestClient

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
