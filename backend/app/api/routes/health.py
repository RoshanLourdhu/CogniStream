"""Health and readiness check API routes."""

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.db.clickhouse import ClickHouseConnectionManager, clickhouse_manager

router = APIRouter(tags=["Health"])


def get_clickhouse_manager() -> ClickHouseConnectionManager:
    """Provide the configured ClickHouse connection manager for readiness checks."""
    return clickhouse_manager


@router.get("/health", summary="Application liveness check")
def health_check() -> dict[str, str]:
    """Return service liveness status and application metadata."""
    return {
        "status": "healthy",
        "service": settings.project_name,
        "version": settings.version,
        "environment": settings.environment,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/health/ready", summary="Application and database readiness check")
def readiness_check(
    manager: ClickHouseConnectionManager = Depends(get_clickhouse_manager),
) -> Any:
    """Report whether the backend can serve requests with its configured persistence."""
    timestamp = datetime.now(timezone.utc).isoformat()
    base_payload: dict[str, Any] = {
        "service": settings.project_name,
        "version": settings.version,
        "environment": settings.environment,
        "timestamp": timestamp,
    }

    if not manager.enabled:
        return {
            "status": "ready",
            **base_payload,
            "database": {
                "backend": "in_memory",
                "status": "ready",
                "enabled": False,
            },
        }

    try:
        reachable = bool(manager.ping())
    except Exception:
        reachable = False

    if not reachable:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "not_ready",
                **base_payload,
                "database": {
                    "backend": "clickhouse",
                    "status": "unavailable",
                    "enabled": True,
                    "detail": "ClickHouse database is unavailable.",
                },
            },
        )

    db_meta = manager.health_status()
    return {
        "status": "ready",
        **base_payload,
        "database": {
            "backend": "clickhouse",
            "status": "connected",
            "enabled": True,
            "database": db_meta.get("database"),
            "table": db_meta.get("table"),
        },
    }
