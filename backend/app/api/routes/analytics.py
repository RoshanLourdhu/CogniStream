"""FastAPI routes for CogniStream developer productivity analytics."""

from datetime import datetime

from fastapi import APIRouter, Path, Query, status

from app.models.activity import ActivitySource, ErrorResponse
from app.models.analytics import (
    ActivitySummaryResponse,
    CodingSessionsAnalyticsResponse,
    ContextSwitchingAnalyticsResponse,
    DataQualityResponse,
    DeveloperActivityAnalyticsResponse,
    FocusAnalyticsResponse,
    HistoricalTrendsResponse,
    InterruptionAnalyticsResponse,
    TrendGranularity,
)
from app.services.analytics_service import analytics_service
from app.services.data_quality_service import data_quality_service

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get(
    "/summary",
    response_model=ActivitySummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get overall activity summary",
    response_description="Descriptive activity summary (zeroed with has_data=false when empty).",
    responses={
        status.HTTP_422_UNPROCESSABLE_ENTITY: {
            "model": ErrorResponse,
            "description": "Invalid query parameter or start_date > end_date.",
        },
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ErrorResponse,
            "description": "Persistence backend unavailable.",
        },
    },
)
def get_activity_summary(
    developer_id: str | None = Query(
        default=None, min_length=1, max_length=255, description="Filter by developer ID."
    ),
    source: ActivitySource | None = Query(default=None, description="Filter by source."),
    start_date: datetime | None = Query(default=None, description="Inclusive ISO-8601 start."),
    end_date: datetime | None = Query(default=None, description="Inclusive ISO-8601 end."),
) -> ActivitySummaryResponse:
    """Return descriptive activity statistics across stored events."""
    return analytics_service.get_summary(
        developer_id=developer_id,
        source=source,
        start_date=start_date,
        end_date=end_date,
    )


@router.get(
    "/developer/{developer_id}",
    response_model=DeveloperActivityAnalyticsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get analytics for a specific developer",
    response_description="Developer-specific activity distributions, daily aggregates, and timeline.",
    responses={
        status.HTTP_404_NOT_FOUND: {
            "model": ErrorResponse,
            "description": "No matching activity events found for developer_id.",
        },
        status.HTTP_422_UNPROCESSABLE_ENTITY: {
            "model": ErrorResponse,
            "description": "Invalid developer_id, query parameter, or date range.",
        },
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ErrorResponse,
            "description": "Persistence backend unavailable.",
        },
    },
)
def get_developer_analytics(
    developer_id: str = Path(
        ..., min_length=1, max_length=255, description="Unique identifier of the developer."
    ),
    source: ActivitySource | None = Query(default=None, description="Filter by source."),
    start_date: datetime | None = Query(default=None, description="Inclusive ISO-8601 start."),
    end_date: datetime | None = Query(default=None, description="Inclusive ISO-8601 end."),
    limit: int = Query(default=100, ge=1, le=1000, description="Max timeline entries."),
) -> DeveloperActivityAnalyticsResponse:
    """Return activity distribution, daily aggregates, and timeline for a developer."""
    return analytics_service.get_developer_analytics(
        developer_id,
        source=source,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
    )


@router.get(
    "/focus",
    response_model=FocusAnalyticsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get focus and deep-work analytics",
    response_description="Focus duration and ratio metrics with explicit pending_metrics.",
    responses={
        status.HTTP_422_UNPROCESSABLE_ENTITY: {
            "model": ErrorResponse,
            "description": "Invalid query parameter or start_date > end_date.",
        },
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ErrorResponse,
            "description": "Persistence backend unavailable.",
        },
    },
)
def get_focus_analytics(
    developer_id: str | None = Query(
        default=None, min_length=1, max_length=255, description="Filter by developer ID."
    ),
    start_date: datetime | None = Query(default=None, description="Inclusive ISO-8601 start."),
    end_date: datetime | None = Query(default=None, description="Inclusive ISO-8601 end."),
) -> FocusAnalyticsResponse:
    """Return focus duration and ratio metrics supported by current telemetry."""
    return analytics_service.get_focus_analytics(
        developer_id=developer_id,
        start_date=start_date,
        end_date=end_date,
    )


@router.get(
    "/context-switching",
    response_model=ContextSwitchingAnalyticsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get context-switching analytics",
    response_description="Observed source and context-tag transitions with explicit pending_metrics.",
    responses={
        status.HTTP_422_UNPROCESSABLE_ENTITY: {
            "model": ErrorResponse,
            "description": "Invalid query parameter or start_date > end_date.",
        },
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ErrorResponse,
            "description": "Persistence backend unavailable.",
        },
    },
)
def get_context_switching_analytics(
    developer_id: str | None = Query(
        default=None, min_length=1, max_length=255, description="Filter by developer ID."
    ),
    start_date: datetime | None = Query(default=None, description="Inclusive ISO-8601 start."),
    end_date: datetime | None = Query(default=None, description="Inclusive ISO-8601 end."),
) -> ContextSwitchingAnalyticsResponse:
    """Return observed source and context-tag transition metrics."""
    return analytics_service.get_context_switching_analytics(
        developer_id=developer_id,
        start_date=start_date,
        end_date=end_date,
    )


@router.get(
    "/interruptions",
    response_model=InterruptionAnalyticsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get interruption analytics",
    response_description="Interruption counts, source distribution, and daily trend.",
    responses={
        status.HTTP_422_UNPROCESSABLE_ENTITY: {
            "model": ErrorResponse,
            "description": "Invalid query parameter or start_date > end_date.",
        },
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ErrorResponse,
            "description": "Persistence backend unavailable.",
        },
    },
)
def get_interruption_analytics(
    developer_id: str | None = Query(
        default=None, min_length=1, max_length=255, description="Filter by developer ID."
    ),
    source: ActivitySource | None = Query(default=None, description="Filter by source."),
    start_date: datetime | None = Query(default=None, description="Inclusive ISO-8601 start."),
    end_date: datetime | None = Query(default=None, description="Inclusive ISO-8601 end."),
) -> InterruptionAnalyticsResponse:
    """Return interruption counts, source distribution, and daily trend."""
    return analytics_service.get_interruption_analytics(
        developer_id=developer_id,
        source=source,
        start_date=start_date,
        end_date=end_date,
    )


@router.get(
    "/sessions",
    response_model=CodingSessionsAnalyticsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get developer coding session analytics",
    response_description="Operationally identified coding sessions and active duration statistics.",
    responses={
        status.HTTP_422_UNPROCESSABLE_ENTITY: {
            "model": ErrorResponse,
            "description": "Invalid query parameter or start_date > end_date.",
        },
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ErrorResponse,
            "description": "Persistence backend unavailable.",
        },
    },
)
def get_coding_sessions_analytics(
    developer_id: str | None = Query(
        default=None, min_length=1, max_length=255, description="Filter by developer ID."
    ),
    start_date: datetime | None = Query(default=None, description="Inclusive ISO-8601 start."),
    end_date: datetime | None = Query(default=None, description="Inclusive ISO-8601 end."),
    limit: int = Query(default=100, ge=1, le=1000, description="Max session details to return."),
) -> CodingSessionsAnalyticsResponse:
    """Identify coding sessions and return session-level duration and count statistics."""
    return analytics_service.get_coding_sessions_analytics(
        developer_id=developer_id,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
    )


@router.get(
    "/data-quality",
    response_model=DataQualityResponse,
    status_code=status.HTTP_200_OK,
    summary="Get activity data quality report",
    response_description="Validation issue summary, quality score, and event breakdown.",
    responses={
        status.HTTP_422_UNPROCESSABLE_ENTITY: {
            "model": ErrorResponse,
            "description": "Invalid query parameter or start_date > end_date.",
        },
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ErrorResponse,
            "description": "Persistence backend unavailable.",
        },
    },
)
def get_data_quality_report(
    developer_id: str | None = Query(
        default=None, min_length=1, max_length=255, description="Filter by developer ID."
    ),
    source: ActivitySource | None = Query(default=None, description="Filter by source."),
    start_date: datetime | None = Query(default=None, description="Inclusive ISO-8601 start."),
    end_date: datetime | None = Query(default=None, description="Inclusive ISO-8601 end."),
    limit: int = Query(default=100, ge=1, le=1000, description="Max validation issues to return."),
) -> DataQualityResponse:
    """Return structural, temporal, and logical quality assessment for stored events."""
    return data_quality_service.get_repository_quality_report(
        developer_id=developer_id,
        source=source,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
    )


@router.get(
    "/trends",
    response_model=HistoricalTrendsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get historical developer activity and focus trends",
    response_description="Daily or weekly historical trends and per-developer comparisons.",
    responses={
        status.HTTP_422_UNPROCESSABLE_ENTITY: {
            "model": ErrorResponse,
            "description": "Invalid query parameter, granularity, or start_date > end_date.",
        },
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ErrorResponse,
            "description": "Persistence backend unavailable.",
        },
    },
)
def get_historical_trends(
    developer_id: str | None = Query(
        default=None, min_length=1, max_length=255, description="Filter by developer ID."
    ),
    start_date: datetime | None = Query(default=None, description="Inclusive ISO-8601 start."),
    end_date: datetime | None = Query(default=None, description="Inclusive ISO-8601 end."),
    granularity: TrendGranularity = Query(
        default=TrendGranularity.DAILY,
        description="Aggregation granularity: daily or weekly.",
    ),
    limit: int = Query(default=90, ge=1, le=365, description="Max time buckets to return."),
) -> HistoricalTrendsResponse:
    """Return daily or weekly activity, focus-session, and context-switching trends."""
    return analytics_service.get_historical_trends(
        developer_id=developer_id,
        start_date=start_date,
        end_date=end_date,
        granularity=granularity,
        limit=limit,
    )
