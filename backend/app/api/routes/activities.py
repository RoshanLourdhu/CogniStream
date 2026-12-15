"""Developer activity ingestion and retrieval API routes."""

from fastapi import APIRouter, status

from app.models.activity import (
    ActivityIngestResponse,
    ActivityListResponse,
    DeveloperActivityEvent,
    ErrorResponse,
)
from app.services.activity_service import activity_service

router = APIRouter(prefix="/activities", tags=["Activities"])


@router.post(
    "",
    response_model=ActivityIngestResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ingest a developer activity event",
    responses={
        status.HTTP_409_CONFLICT: {
            "model": ErrorResponse,
            "description": "Duplicate event_id already ingested in the current session.",
        },
        status.HTTP_422_UNPROCESSABLE_ENTITY: {
            "model": ErrorResponse,
            "description": "Validation error in the submitted activity payload.",
        },
        status.HTTP_500_INTERNAL_SERVER_ERROR: {
            "model": ErrorResponse,
            "description": "Unexpected internal server error.",
        },
    },
)
def ingest_activity(event: DeveloperActivityEvent) -> ActivityIngestResponse:
    """Validate and accept a developer activity event into the current session."""
    return activity_service.ingest_activity(event)


@router.get(
    "",
    response_model=ActivityListResponse,
    status_code=status.HTTP_200_OK,
    summary="List session developer activity events",
    responses={
        status.HTTP_500_INTERNAL_SERVER_ERROR: {
            "model": ErrorResponse,
            "description": "Unexpected internal server error.",
        },
    },
)
def list_activities() -> ActivityListResponse:
    """Return developer activity events received during the current session."""
    return activity_service.list_activities()
