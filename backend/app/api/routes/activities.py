"""Developer activity ingestion and retrieval API routes."""

from fastapi import APIRouter, Query, status

from app.models.activity import (
    ActivityIngestResponse,
    ActivityListResponse,
    ActivitySource,
    BatchActivityRequest,
    BatchIngestResponse,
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
            "description": "Duplicate event_id already ingested.",
        },
        status.HTTP_422_UNPROCESSABLE_ENTITY: {
            "model": ErrorResponse,
            "description": "Validation error in the submitted activity payload.",
        },
        status.HTTP_500_INTERNAL_SERVER_ERROR: {
            "model": ErrorResponse,
            "description": "Unexpected internal server error.",
        },
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ErrorResponse,
            "description": "Persistence backend unavailable.",
        },
    },
)
def ingest_activity(event: DeveloperActivityEvent) -> ActivityIngestResponse:
    """Validate and accept a developer activity event."""
    return activity_service.ingest_activity(event)


@router.post(
    "/batch",
    response_model=BatchIngestResponse,
    status_code=status.HTTP_200_OK,
    summary="Ingest a batch of developer activity events",
    responses={
        status.HTTP_422_UNPROCESSABLE_ENTITY: {
            "model": ErrorResponse,
            "description": "Invalid batch request envelope.",
        },
        status.HTTP_500_INTERNAL_SERVER_ERROR: {
            "model": ErrorResponse,
            "description": "Unexpected internal server error.",
        },
    },
)
def ingest_activity_batch(payload: BatchActivityRequest) -> BatchIngestResponse:
    """Validate, normalize, deduplicate, and ingest a batch of events with observability metrics."""
    return activity_service.ingest_activity_batch(payload.events)


@router.get(
    "",
    response_model=ActivityListResponse,
    status_code=status.HTTP_200_OK,
    summary="List developer activity events",
    responses={
        status.HTTP_500_INTERNAL_SERVER_ERROR: {
            "model": ErrorResponse,
            "description": "Unexpected internal server error.",
        },
    },
)
def list_activities(
    developer_id: str | None = Query(default=None, description="Filter by developer ID."),
    source: ActivitySource | None = Query(default=None, description="Filter by source."),
    limit: int | None = Query(default=None, ge=1, le=1000, description="Max events to return."),
) -> ActivityListResponse:
    """Return stored developer activity events with optional filtering."""
    return activity_service.list_activities(
        developer_id=developer_id,
        source=source,
        limit=limit,
    )
