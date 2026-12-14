"""Developer activity ingestion and retrieval API routes."""

from fastapi import APIRouter, status

from app.models.activity import (
    ActivityIngestResponse,
    ActivityListResponse,
    DeveloperActivityEvent,
)
from app.services.activity_service import activity_service

router = APIRouter(prefix="/activities", tags=["Activities"])


@router.post(
    "",
    response_model=ActivityIngestResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ingest a developer activity event",
)
def ingest_activity(event: DeveloperActivityEvent) -> ActivityIngestResponse:
    """Validate and accept a developer activity event into the current session."""
    return activity_service.ingest_activity(event)


@router.get(
    "",
    response_model=ActivityListResponse,
    status_code=status.HTTP_200_OK,
    summary="List session developer activity events",
)
def list_activities() -> ActivityListResponse:
    """Return developer activity events received during the current session."""
    return activity_service.list_activities()
