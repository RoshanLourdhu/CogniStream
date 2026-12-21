"""Pydantic response schemas for CogniStream developer analytics endpoints."""

from datetime import datetime

from pydantic import BaseModel, Field


class ObservationPeriod(BaseModel):
    """Time span covered by the analyzed activity events."""

    start_timestamp: datetime | None = None
    end_timestamp: datetime | None = None
    span_hours: float = 0.0


class ActivitySummaryResponse(BaseModel):
    """Descriptive activity statistics computed from stored events."""

    total_events: int
    active_developer_count: int
    active_developers: list[str]
    events_by_source: dict[str, int]
    events_by_type: dict[str, int]
    events_by_category: dict[str, int]
    total_duration_sec: int
    total_duration_minutes: float
    observation_period: ObservationPeriod
    storage_mode: str


class DailyAggregate(BaseModel):
    """Daily activity summary for a developer."""

    date: str
    event_count: int
    total_duration_sec: int
    interruption_count: int


class TimelineEntry(BaseModel):
    """Chronological developer activity entry."""

    event_id: str
    timestamp: datetime
    source: str
    event_type: str
    duration_sec: int
    is_interruption: bool | None = None


class DeveloperActivityAnalyticsResponse(BaseModel):
    """Developer-specific activity breakdown and timeline."""

    developer_id: str
    total_events: int
    total_duration_sec: int
    total_duration_minutes: float
    source_distribution: dict[str, int]
    activity_type_distribution: dict[str, int]
    daily_aggregates: list[DailyAggregate]
    timeline: list[TimelineEntry]
    storage_mode: str


class FocusAnalyticsResponse(BaseModel):
    """Focus and deep-work metrics supported by current event telemetry."""

    total_events: int
    focus_event_count: int
    deep_work_duration_sec: int
    deep_work_duration_minutes: float
    avg_focus_session_minutes: float
    focus_ratio: float
    pending_metrics: list[str] = Field(default_factory=list)
    note: str
    storage_mode: str


class ContextSwitchingAnalyticsResponse(BaseModel):
    """Observed source and context-tag transition metrics."""

    total_events: int
    observed_source_switches: int
    observed_context_tag_switches: int
    context_switch_rate: float
    pending_metrics: list[str] = Field(default_factory=list)
    note: str
    storage_mode: str


class DailyInterruptionPoint(BaseModel):
    """Daily interruption trend point."""

    date: str
    interruption_count: int
    total_events: int


class InterruptionAnalyticsResponse(BaseModel):
    """Interruption counts, source distribution, and daily trend."""

    total_events: int
    interruption_count: int
    interruption_percentage: float
    interruption_duration_sec: int
    interruption_duration_minutes: float
    interruptions_by_source: dict[str, int]
    daily_interruption_trend: list[DailyInterruptionPoint]
    storage_mode: str
