"""Pydantic response schemas for CogniStream developer analytics endpoints."""

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class AnalyticsAppliedFilters(BaseModel):
    """Normalized query filters applied to an analytics response."""

    developer_id: str | None = Field(
        default=None,
        description="Developer identifier filter applied to the query, if any.",
    )
    source: str | None = Field(
        default=None,
        description="Activity source filter applied to the query, if any.",
    )
    start_date: datetime | None = Field(
        default=None,
        description="Inclusive UTC start timestamp filter applied, if any.",
    )
    end_date: datetime | None = Field(
        default=None,
        description="Inclusive UTC end timestamp filter applied, if any.",
    )


class ObservationPeriod(BaseModel):
    """Time span covered by the analyzed activity events."""

    start_timestamp: datetime | None = Field(
        default=None,
        description="Earliest event timestamp in the analyzed dataset (UTC).",
    )
    end_timestamp: datetime | None = Field(
        default=None,
        description="Latest event timestamp in the analyzed dataset (UTC).",
    )
    span_hours: float = Field(
        default=0.0,
        ge=0.0,
        description="Elapsed hours between earliest and latest observed events.",
    )


class ActivitySummaryResponse(BaseModel):
    """Descriptive activity statistics computed from stored events."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "has_data": True,
                "total_events": 4,
                "active_developer_count": 2,
                "active_developers": ["DEV-01", "DEV-02"],
                "events_by_source": {"vscode": 2, "slack": 1, "github": 1},
                "events_by_type": {"active_coding": 2, "slack_message_thread": 1, "pr_review": 1},
                "events_by_category": {"deep_work": 2, "communication": 1, "code_review": 1},
                "total_duration_sec": 2700,
                "total_duration_minutes": 45.0,
                "observation_period": {
                    "start_timestamp": "2026-12-20T09:00:00Z",
                    "end_timestamp": "2026-12-21T11:00:00Z",
                    "span_hours": 26.0,
                },
                "applied_filters": {
                    "developer_id": None,
                    "source": None,
                    "start_date": None,
                    "end_date": None,
                },
                "storage_mode": "in-memory (session-only)",
            }
        }
    )

    has_data: bool = Field(
        ...,
        description="True when one or more matching activity events were analyzed.",
    )
    total_events: int = Field(
        ...,
        ge=0,
        description="Total deduplicated activity events matching the applied filters.",
    )
    active_developer_count: int = Field(
        ...,
        ge=0,
        description="Count of distinct developers present in the analyzed events.",
    )
    active_developers: list[str] = Field(
        default_factory=list,
        description="Sorted list of distinct developer identifiers.",
    )
    events_by_source: dict[str, int] = Field(
        default_factory=dict,
        description="Event count grouped by normalized source.",
    )
    events_by_type: dict[str, int] = Field(
        default_factory=dict,
        description="Event count grouped by preserved original event_type.",
    )
    events_by_category: dict[str, int] = Field(
        default_factory=dict,
        description="Event count grouped by activity category when provided.",
    )
    total_duration_sec: int = Field(
        ...,
        ge=0,
        description="Sum of valid non-negative event durations in seconds.",
    )
    total_duration_minutes: float = Field(
        ...,
        ge=0.0,
        description="Sum of valid non-negative event durations in minutes.",
    )
    observation_period: ObservationPeriod = Field(
        ...,
        description="Timestamp bounds spanned by the analyzed events.",
    )
    applied_filters: AnalyticsAppliedFilters = Field(
        default_factory=AnalyticsAppliedFilters,
        description="Normalized filters applied to this query.",
    )
    storage_mode: str = Field(
        ...,
        description="Active persistence backend mode (in-memory or clickhouse).",
    )


class DailyAggregate(BaseModel):
    """Daily activity summary for a developer."""

    date: str = Field(..., description="UTC calendar date (YYYY-MM-DD).")
    event_count: int = Field(..., ge=0, description="Events recorded on this date.")
    total_duration_sec: int = Field(
        ...,
        ge=0,
        description="Sum of observed event durations on this date in seconds.",
    )
    interruption_count: int = Field(
        ...,
        ge=0,
        description="Interruption events recorded on this date.",
    )


class TimelineEntry(BaseModel):
    """Chronological developer activity entry."""

    event_id: str = Field(..., description="Unique event identifier.")
    timestamp: datetime = Field(..., description="Event timestamp in UTC.")
    source: str = Field(..., description="Normalized activity source.")
    event_type: str = Field(..., description="Original event type.")
    duration_sec: int = Field(..., ge=0, description="Observed duration in seconds.")
    is_interruption: bool | None = Field(
        default=None,
        description="Explicit interruption flag when provided; null otherwise.",
    )


class DeveloperActivityAnalyticsResponse(BaseModel):
    """Developer-specific activity breakdown and timeline."""

    has_data: bool = Field(
        ...,
        description="True when one or more events were found for the developer.",
    )
    developer_id: str = Field(..., description="Target developer identifier.")
    total_events: int = Field(..., ge=0, description="Total matching events.")
    total_duration_sec: int = Field(
        ...,
        ge=0,
        description="Total observed duration in seconds.",
    )
    total_duration_minutes: float = Field(
        ...,
        ge=0.0,
        description="Total observed duration in minutes.",
    )
    source_distribution: dict[str, int] = Field(
        default_factory=dict,
        description="Event count grouped by normalized source.",
    )
    activity_type_distribution: dict[str, int] = Field(
        default_factory=dict,
        description="Event count grouped by original event_type.",
    )
    daily_aggregates: list[DailyAggregate] = Field(
        default_factory=list,
        description="Chronological daily activity totals.",
    )
    timeline: list[TimelineEntry] = Field(
        default_factory=list,
        description="Chronological list of developer activity events.",
    )
    applied_filters: AnalyticsAppliedFilters = Field(
        default_factory=AnalyticsAppliedFilters,
        description="Normalized filters applied to this query.",
    )
    storage_mode: str = Field(..., description="Active persistence backend mode.")


class FocusAnalyticsResponse(BaseModel):
    """Focus and deep-work metrics supported by current event telemetry."""

    has_data: bool = Field(
        ...,
        description="True when one or more matching activity events were analyzed.",
    )
    total_events: int = Field(..., ge=0, description="Total analyzed events.")
    focus_event_count: int = Field(
        ...,
        ge=0,
        description="Count of uninterrupted coding/deep-work events.",
    )
    deep_work_duration_sec: int = Field(
        ...,
        ge=0,
        description="Total duration of uninterrupted focus events in seconds.",
    )
    deep_work_duration_minutes: float = Field(
        ...,
        ge=0.0,
        description="Total duration of uninterrupted focus events in minutes.",
    )
    avg_focus_session_minutes: float = Field(
        ...,
        ge=0.0,
        description="Mean duration per focus event in minutes.",
    )
    focus_ratio: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Ratio of focus_event_count to total_events (0.0 when empty).",
    )
    pending_metrics: list[str] = Field(
        default_factory=list,
        description="Metrics not yet implemented and intentionally omitted.",
    )
    note: str = Field(..., description="Methodology and limitation note.")
    applied_filters: AnalyticsAppliedFilters = Field(
        default_factory=AnalyticsAppliedFilters,
        description="Normalized filters applied to this query.",
    )
    storage_mode: str = Field(..., description="Active persistence backend mode.")


class DailyContextSwitchPoint(BaseModel):
    """Daily context-switching counts."""

    date: str = Field(..., description="UTC calendar date (YYYY-MM-DD).")
    category_switches: int = Field(
        ...,
        ge=0,
        description="Consecutive per-developer category transitions on this date.",
    )
    source_switches: int = Field(
        ...,
        ge=0,
        description="Consecutive per-developer source transitions on this date.",
    )
    total_events: int = Field(..., ge=0, description="Eligible events on this date.")


class ContextSwitchingAnalyticsResponse(BaseModel):
    """Observed source/category/context-tag transitions and estimated switch tax."""

    has_data: bool = Field(
        ...,
        description="True when one or more matching activity events were analyzed.",
    )
    total_events: int = Field(..., ge=0, description="Total analyzed events.")
    eligible_events: int = Field(
        ...,
        ge=0,
        description="Non-idle events eligible for context-switch transition analysis.",
    )
    total_context_switches: int = Field(
        ...,
        ge=0,
        description="Canonical context switches (consecutive per-developer category transitions).",
    )
    observed_category_switches: int = Field(
        ...,
        ge=0,
        description="Consecutive per-developer transitions between different activity categories.",
    )
    observed_source_switches: int = Field(
        ...,
        ge=0,
        description="Consecutive per-developer transitions between different sources.",
    )
    observed_context_tag_switches: int = Field(
        ...,
        ge=0,
        description="Consecutive per-developer transitions between different context tags.",
    )
    context_switch_rate: float = Field(
        ...,
        ge=0.0,
        description="Observed source switches divided by total_events.",
    )
    context_switches_per_hour: float = Field(
        ...,
        ge=0.0,
        description="Canonical category switches divided by total per-developer observation hours.",
    )
    estimated_switch_tax_seconds: int = Field(
        ...,
        ge=0,
        description="Estimated heuristic context-switch cost in seconds (not measured recovery time).",
    )
    estimated_switch_tax_minutes: float = Field(
        ...,
        ge=0.0,
        description="Estimated heuristic context-switch cost in minutes.",
    )
    tax_estimation_assumption: str = Field(
        ...,
        description="Documented heuristic constant and distinction from measured recovery time.",
    )
    switch_definition: str = Field(
        ...,
        description="Canonical definition of eligible events and context-switch transitions.",
    )
    category_switch_distribution: dict[str, int] = Field(
        default_factory=dict,
        description="Target categories transitioned into during observed category switches.",
    )
    switches_by_developer: dict[str, int] = Field(
        default_factory=dict,
        description="Canonical category context switches grouped by developer_id.",
    )
    daily_context_switches: list[DailyContextSwitchPoint] = Field(
        default_factory=list,
        description="Chronological daily category and source switch counts.",
    )
    pending_metrics: list[str] = Field(
        default_factory=list,
        description="Metrics not yet implemented and intentionally omitted.",
    )
    note: str = Field(..., description="Methodology and limitation note.")
    applied_filters: AnalyticsAppliedFilters = Field(
        default_factory=AnalyticsAppliedFilters,
        description="Normalized filters applied to this query.",
    )
    storage_mode: str = Field(..., description="Active persistence backend mode.")


class DailyInterruptionPoint(BaseModel):
    """Daily interruption trend point."""

    date: str = Field(..., description="UTC calendar date (YYYY-MM-DD).")
    interruption_count: int = Field(
        ...,
        ge=0,
        description="Interruption events on this date.",
    )
    total_events: int = Field(..., ge=0, description="Total events on this date.")


class InterruptionAnalyticsResponse(BaseModel):
    """Interruption counts, source distribution, and daily trend."""

    has_data: bool = Field(
        ...,
        description="True when one or more matching activity events were analyzed.",
    )
    total_events: int = Field(..., ge=0, description="Total analyzed events.")
    interruption_count: int = Field(
        ...,
        ge=0,
        description="Total events flagged as interruptions.",
    )
    interruption_percentage: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        description="Percentage of analyzed events flagged as interruptions.",
    )
    interruption_duration_sec: int = Field(
        ...,
        ge=0,
        description="Total duration of interruption events in seconds.",
    )
    interruption_duration_minutes: float = Field(
        ...,
        ge=0.0,
        description="Total duration of interruption events in minutes.",
    )
    interruptions_by_source: dict[str, int] = Field(
        default_factory=dict,
        description="Interruption count grouped by normalized source.",
    )
    daily_interruption_trend: list[DailyInterruptionPoint] = Field(
        default_factory=list,
        description="Chronological daily interruption counts.",
    )
    applied_filters: AnalyticsAppliedFilters = Field(
        default_factory=AnalyticsAppliedFilters,
        description="Normalized filters applied to this query.",
    )
    storage_mode: str = Field(..., description="Active persistence backend mode.")


class CodingSessionDetail(BaseModel):
    """Operationally identified uninterrupted coding session."""

    session_id: str = Field(..., description="Deterministic session identifier.")
    developer_id: str = Field(..., description="Developer identifier.")
    session_start: datetime = Field(..., description="First event start in UTC.")
    session_end: datetime = Field(..., description="Last event end in UTC.")
    duration_seconds: int = Field(
        ...,
        ge=0,
        description="Merged active coding duration in seconds (excludes idle gaps).",
    )
    elapsed_span_seconds: int = Field(
        ...,
        ge=0,
        description="Wall-clock span from session_start to session_end in seconds.",
    )
    event_count: int = Field(
        ...,
        ge=1,
        description="Number of coding events grouped into this session.",
    )


class DailySessionMetric(BaseModel):
    """Daily coding session count and active coding duration."""

    date: str = Field(..., description="UTC calendar date (YYYY-MM-DD).")
    session_count: int = Field(
        ...,
        ge=0,
        description="Coding sessions started on this date.",
    )
    coding_duration_seconds: int = Field(
        ...,
        ge=0,
        description="Merged active coding duration on this date in seconds.",
    )
    coding_duration_minutes: float = Field(
        ...,
        ge=0.0,
        description="Merged active coding duration on this date in minutes.",
    )


class CodingSessionsAnalyticsResponse(BaseModel):
    """Session-level coding analytics computed from stored activity events."""

    has_data: bool = Field(
        ...,
        description="True when one or more coding sessions were identified.",
    )
    session_definition: str = Field(
        ...,
        description="Operational definition of a coding session.",
    )
    session_gap_threshold_seconds: int = Field(
        ...,
        ge=1,
        description="Maximum inactivity gap in seconds before splitting sessions.",
    )
    duration_methodology: str = Field(
        ...,
        description="Explanation of active interval merging vs elapsed wall-clock span.",
    )
    total_coding_sessions: int = Field(
        ...,
        ge=0,
        description="Total identified coding sessions.",
    )
    total_coding_duration_seconds: int = Field(
        ...,
        ge=0,
        description="Sum of merged active coding durations in seconds.",
    )
    total_coding_duration_minutes: float = Field(
        ...,
        ge=0.0,
        description="Sum of merged active coding durations in minutes.",
    )
    average_session_duration_minutes: float = Field(
        ...,
        ge=0.0,
        description="Mean active coding session duration in minutes.",
    )
    longest_session_duration_minutes: float = Field(
        ...,
        ge=0.0,
        description="Longest active coding session duration in minutes.",
    )
    shortest_session_duration_minutes: float = Field(
        ...,
        ge=0.0,
        description="Shortest active coding session duration in minutes.",
    )
    sessions_by_developer: dict[str, int] = Field(
        default_factory=dict,
        description="Session count grouped by developer_id.",
    )
    daily_session_count: dict[str, int] = Field(
        default_factory=dict,
        description="Session count grouped by UTC date (YYYY-MM-DD).",
    )
    daily_coding_duration: list[DailySessionMetric] = Field(
        default_factory=list,
        description="Daily coding session counts and active durations.",
    )
    sessions: list[CodingSessionDetail] = Field(
        default_factory=list,
        description="Individual identified coding sessions.",
    )
    applied_filters: AnalyticsAppliedFilters = Field(
        default_factory=AnalyticsAppliedFilters,
        description="Normalized filters applied to this query.",
    )
    storage_mode: str = Field(..., description="Active persistence backend mode.")


class DataQualityIssue(BaseModel):
    """Individual validation error or quality warning detected for an event."""

    index: int = Field(..., ge=0, description="Zero-based index in the evaluated sequence.")
    event_id: str | None = Field(default=None, description="Event ID if available.")
    severity: str = Field(..., description="Severity level: 'error' or 'warning'.")
    issue_code: str = Field(..., description="Machine-readable quality issue code.")
    message: str = Field(..., description="Human-readable diagnostic description.")


class EventQualityBreakdown(BaseModel):
    """Distribution of evaluated events by canonical type and source."""

    by_canonical_type: dict[str, int] = Field(
        default_factory=dict,
        description="Event counts grouped by canonical event type.",
    )
    by_source: dict[str, int] = Field(
        default_factory=dict,
        description="Event counts grouped by normalized source.",
    )


class DataQualityResponse(BaseModel):
    """Structured data quality assessment report for activity events."""

    has_data: bool = Field(
        ...,
        description="True when one or more matching events were evaluated.",
    )
    total_events: int = Field(..., ge=0, description="Total evaluated events.")
    valid_events: int = Field(
        ...,
        ge=0,
        description="Events passing all hard validation rules (may include warnings).",
    )
    invalid_events: int = Field(
        ...,
        ge=0,
        description="Events failing hard schema or field validation.",
    )
    warning_events: int = Field(
        ...,
        ge=0,
        description="Valid events flagged with one or more quality warnings.",
    )
    duplicate_events: int = Field(
        ...,
        ge=0,
        description="Duplicate event_id occurrences detected.",
    )
    unknown_event_types: int = Field(
        ...,
        ge=0,
        description="Events classified as canonical 'other' due to unknown event_type.",
    )
    invalid_timestamps: int = Field(
        ...,
        ge=0,
        description="Events with invalid or missing timestamps.",
    )
    quality_score: float | None = Field(
        default=None,
        ge=0.0,
        le=100.0,
        description="Transparent heuristic quality score (0-100), or null when total_events is 0.",
    )
    score_methodology: str = Field(
        ...,
        description="Formula and limitations for quality_score.",
    )
    issue_counts: dict[str, int] = Field(
        default_factory=dict,
        description="Counts of validation issues grouped by issue_code.",
    )
    breakdown: EventQualityBreakdown = Field(
        default_factory=EventQualityBreakdown,
        description="Event counts by canonical type and source.",
    )
    validation_issues: list[DataQualityIssue] = Field(
        default_factory=list,
        description="Sampled validation errors and quality warnings (bounded by limit).",
    )
    applied_filters: AnalyticsAppliedFilters = Field(
        default_factory=AnalyticsAppliedFilters,
        description="Normalized filters applied to this report.",
    )
    storage_mode: str = Field(..., description="Active persistence backend mode.")


class TrendGranularity(str, Enum):
    """Supported time-bucket granularities for historical trend analytics."""

    DAILY = "daily"
    WEEKLY = "weekly"


class TrendAppliedFilters(AnalyticsAppliedFilters):
    """Normalized query filters including trend granularity."""

    granularity: TrendGranularity = Field(
        default=TrendGranularity.DAILY,
        description="Time-bucket aggregation granularity (daily or weekly).",
    )


class TrendBucketPoint(BaseModel):
    """Aggregated activity, focus, and context-switching metrics for one time bucket."""

    date: str = Field(
        ...,
        description="Bucket start date in UTC (YYYY-MM-DD; Monday for weekly granularity).",
    )
    total_events: int = Field(..., ge=0, description="Total deduplicated events in bucket.")
    coding_events: int = Field(
        ...,
        ge=0,
        description="Uninterrupted coding/deep-work events (excludes idle).",
    )
    communication_events: int = Field(
        ...,
        ge=0,
        description="Canonical communication events (not assumed to be interruptions).",
    )
    interruption_events: int = Field(
        ...,
        ge=0,
        description="Events flagged or classified as interruptions.",
    )
    focus_sessions: int = Field(
        ...,
        ge=0,
        description="Operationally identified coding sessions started in this bucket.",
    )
    active_coding_duration_seconds: int = Field(
        ...,
        ge=0,
        description="Merged non-overlapping active coding duration in seconds.",
    )
    active_coding_duration_minutes: float = Field(
        ...,
        ge=0.0,
        description="Merged non-overlapping active coding duration in minutes.",
    )
    average_session_duration_minutes: float = Field(
        ...,
        ge=0.0,
        description="active_coding_duration_minutes / focus_sessions (0.0 when 0 sessions).",
    )
    context_switches: int = Field(
        ...,
        ge=0,
        description="Canonical category-based context switches in this bucket.",
    )
    context_switches_per_hour: float = Field(
        ...,
        ge=0.0,
        description="Category context switches per observation hour in this bucket.",
    )
    estimated_switch_tax_seconds: int = Field(
        ...,
        ge=0,
        description="Estimated heuristic context-switch tax in seconds.",
    )
    estimated_switch_tax_minutes: float = Field(
        ...,
        ge=0.0,
        description="Estimated heuristic context-switch tax in minutes.",
    )


class DeveloperTrendComparison(BaseModel):
    """Per-developer historical summary over the selected trend window."""

    developer_id: str = Field(..., description="Developer identifier.")
    total_events: int = Field(..., ge=0, description="Total events for this developer.")
    coding_events: int = Field(..., ge=0, description="Uninterrupted coding events.")
    communication_events: int = Field(..., ge=0, description="Communication events.")
    interruption_events: int = Field(..., ge=0, description="Interruption events.")
    focus_sessions: int = Field(..., ge=0, description="Identified coding sessions.")
    active_coding_duration_minutes: float = Field(
        ...,
        ge=0.0,
        description="Merged active coding duration in minutes.",
    )
    context_switches: int = Field(..., ge=0, description="Canonical category switches.")


class HistoricalTrendsResponse(BaseModel):
    """Historical developer productivity and trend analytics response."""

    has_data: bool = Field(
        ...,
        description="True when one or more matching events were analyzed.",
    )
    granularity: TrendGranularity = Field(
        ...,
        description="Aggregation granularity applied (daily or weekly).",
    )
    total_events: int = Field(..., ge=0, description="Total analyzed events.")
    total_buckets: int = Field(..., ge=0, description="Number of time buckets returned.")
    focus_session_frequency_change: float | None = Field(
        default=None,
        description="Change in focus_sessions from first to last bucket (null if < 2 buckets).",
    )
    daily_trends: list[TrendBucketPoint] = Field(
        default_factory=list,
        description="Daily trend points when granularity is daily.",
    )
    trends: list[TrendBucketPoint] = Field(
        default_factory=list,
        description="Chronological trend buckets for the requested granularity.",
    )
    developer_comparisons: list[DeveloperTrendComparison] = Field(
        default_factory=list,
        description="Per-developer summary across the analyzed period.",
    )
    measured_vs_estimated_note: str = Field(
        ...,
        description="Distinguishes measured counts/durations from heuristic switch-tax estimates.",
    )
    applied_filters: TrendAppliedFilters = Field(
        default_factory=TrendAppliedFilters,
        description="Normalized filters applied to this query.",
    )
    storage_mode: str = Field(..., description="Active persistence backend mode.")
