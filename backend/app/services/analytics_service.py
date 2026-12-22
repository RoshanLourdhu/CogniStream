"""Service layer for computing developer analytics from ActivityRepository."""

from collections import Counter, defaultdict
from datetime import datetime, timezone

from fastapi import HTTPException, status

from app.core.exceptions import InvalidDateRangeError
from app.models.activity import ActivitySource, DeveloperActivityEvent
from app.models.analytics import (
    ActivitySummaryResponse,
    ContextSwitchingAnalyticsResponse,
    DailyAggregate,
    DailyInterruptionPoint,
    DeveloperActivityAnalyticsResponse,
    FocusAnalyticsResponse,
    InterruptionAnalyticsResponse,
    ObservationPeriod,
    TimelineEntry,
)
from app.repositories.activity_repository import ActivityRepository
from app.services.activity_service import activity_service


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _extract_duration_sec(event: DeveloperActivityEvent) -> int:
    raw = event.activity_details.get("duration_sec", 0)
    if isinstance(raw, int) and not isinstance(raw, bool) and raw >= 0:
        return raw
    return 0


def _extract_is_interruption(event: DeveloperActivityEvent) -> bool | None:
    raw = event.activity_details.get("is_interruption")
    if isinstance(raw, bool):
        return raw
    return None


def _is_focus_event(event: DeveloperActivityEvent) -> bool:
    if _extract_is_interruption(event) is True:
        return False
    category = str(event.activity_details.get("category", "")).strip().lower()
    if category == "deep_work":
        return True
    if event.event_type.strip().lower() in {"active_coding", "coding"}:
        return True
    return False


def validate_date_range(
    start_date: datetime | None,
    end_date: datetime | None,
) -> tuple[datetime | None, datetime | None]:
    """Normalize optional bounds to UTC and reject inverted date ranges."""
    start_utc = _ensure_utc(start_date) if start_date is not None else None
    end_utc = _ensure_utc(end_date) if end_date is not None else None
    if start_utc is not None and end_utc is not None and start_utc > end_utc:
        raise InvalidDateRangeError(start_utc.isoformat(), end_utc.isoformat())
    return start_utc, end_utc


def deduplicate_events(
    events: list[DeveloperActivityEvent],
) -> list[DeveloperActivityEvent]:
    """Preserve chronological order while deduplicating by event_id."""
    unique: list[DeveloperActivityEvent] = []
    seen_ids: set[str] = set()
    for event in events:
        if event.event_id not in seen_ids:
            seen_ids.add(event.event_id)
            unique.append(event)
    return unique


class AnalyticsService:
    """Computes real descriptive analytics over stored developer activity events."""

    def __init__(self, repository: ActivityRepository | None = None) -> None:
        self._repository_override = repository

    @property
    def repository(self) -> ActivityRepository:
        return self._repository_override or activity_service.repository

    def _fetch_filtered_events(
        self,
        *,
        developer_id: str | None = None,
        source: ActivitySource | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        limit: int | None = None,
    ) -> list[DeveloperActivityEvent]:
        start_utc, end_utc = validate_date_range(start_date, end_date)
        events = self.repository.list_events(
            developer_id=developer_id,
            source=source,
            start_date=start_utc,
            end_date=end_utc,
            limit=None,
        )

        events.sort(key=lambda e: _ensure_utc(e.timestamp))
        events = deduplicate_events(events)
        if limit is not None:
            events = events[:limit]
        return events

    def get_summary(
        self,
        *,
        developer_id: str | None = None,
        source: ActivitySource | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> ActivitySummaryResponse:
        """Return descriptive activity summary across stored events."""
        events = self._fetch_filtered_events(
            developer_id=developer_id,
            source=source,
            start_date=start_date,
            end_date=end_date,
        )

        source_counts = Counter(e.source.value for e in events)
        type_counts = Counter(e.event_type for e in events)
        category_counts: Counter[str] = Counter()
        total_duration_sec = 0

        for event in events:
            total_duration_sec += _extract_duration_sec(event)
            cat = event.activity_details.get("category")
            if isinstance(cat, str) and cat.strip():
                category_counts[cat.strip()] += 1

        developers = sorted({e.developer_id for e in events})
        if events:
            start_ts = _ensure_utc(events[0].timestamp)
            end_ts = _ensure_utc(events[-1].timestamp)
            span_hours = round((end_ts - start_ts).total_seconds() / 3600.0, 2)
        else:
            start_ts = None
            end_ts = None
            span_hours = 0.0

        return ActivitySummaryResponse(
            total_events=len(events),
            active_developer_count=len(developers),
            active_developers=developers,
            events_by_source=dict(source_counts),
            events_by_type=dict(type_counts),
            events_by_category=dict(category_counts),
            total_duration_sec=total_duration_sec,
            total_duration_minutes=round(total_duration_sec / 60.0, 2),
            observation_period=ObservationPeriod(
                start_timestamp=start_ts,
                end_timestamp=end_ts,
                span_hours=span_hours,
            ),
            storage_mode=self.repository.storage_mode,
        )

    def get_developer_analytics(
        self,
        developer_id: str,
        *,
        source: ActivitySource | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        limit: int = 100,
    ) -> DeveloperActivityAnalyticsResponse:
        """Return activity breakdown, daily aggregates, and timeline for a developer."""
        cleaned_id = developer_id.strip()
        if not cleaned_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="developer_id must not be empty.",
            )

        events = self._fetch_filtered_events(
            developer_id=cleaned_id,
            source=source,
            start_date=start_date,
            end_date=end_date,
        )
        if not events:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No activity events found for developer_id '{cleaned_id}'.",
            )

        source_dist = Counter(e.source.value for e in events)
        type_dist = Counter(e.event_type for e in events)
        daily_buckets: dict[str, dict[str, int]] = defaultdict(
            lambda: {"event_count": 0, "total_duration_sec": 0, "interruption_count": 0}
        )

        total_duration_sec = 0
        timeline: list[TimelineEntry] = []

        for event in events:
            duration = _extract_duration_sec(event)
            is_int = _extract_is_interruption(event)
            total_duration_sec += duration

            day_key = _ensure_utc(event.timestamp).date().isoformat()
            daily_buckets[day_key]["event_count"] += 1
            daily_buckets[day_key]["total_duration_sec"] += duration
            if is_int is True:
                daily_buckets[day_key]["interruption_count"] += 1

            timeline.append(
                TimelineEntry(
                    event_id=event.event_id,
                    timestamp=_ensure_utc(event.timestamp),
                    source=event.source.value,
                    event_type=event.event_type,
                    duration_sec=duration,
                    is_interruption=is_int,
                )
            )

        daily_aggregates = [
            DailyAggregate(date=day, **stats)
            for day, stats in sorted(daily_buckets.items())
        ]

        return DeveloperActivityAnalyticsResponse(
            developer_id=cleaned_id,
            total_events=len(events),
            total_duration_sec=total_duration_sec,
            total_duration_minutes=round(total_duration_sec / 60.0, 2),
            source_distribution=dict(source_dist),
            activity_type_distribution=dict(type_dist),
            daily_aggregates=daily_aggregates,
            timeline=timeline[:limit],
            storage_mode=self.repository.storage_mode,
        )

    def get_focus_analytics(
        self,
        *,
        developer_id: str | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> FocusAnalyticsResponse:
        """Compute deep-work duration and focus ratio from stored telemetry."""
        events = self._fetch_filtered_events(
            developer_id=developer_id,
            start_date=start_date,
            end_date=end_date,
        )

        focus_events = [e for e in events if _is_focus_event(e)]
        deep_work_sec = sum(_extract_duration_sec(e) for e in focus_events)
        focus_count = len(focus_events)
        total_count = len(events)

        return FocusAnalyticsResponse(
            total_events=total_count,
            focus_event_count=focus_count,
            deep_work_duration_sec=deep_work_sec,
            deep_work_duration_minutes=round(deep_work_sec / 60.0, 2),
            avg_focus_session_minutes=(
                round((deep_work_sec / 60.0) / focus_count, 2) if focus_count else 0.0
            ),
            focus_ratio=round(focus_count / total_count, 4) if total_count else 0.0,
            pending_metrics=[
                "focus_fragmentation_index",
                "flow_state_stability_estimate",
            ],
            note="Computed from stored focus/deep_work events; advanced Polars flow formulas remain pending.",
            storage_mode=self.repository.storage_mode,
        )

    def get_context_switching_analytics(
        self,
        *,
        developer_id: str | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> ContextSwitchingAnalyticsResponse:
        """Compute observed source and context-tag switches from chronological events."""
        events = self._fetch_filtered_events(
            developer_id=developer_id,
            start_date=start_date,
            end_date=end_date,
        )

        by_dev: dict[str, list[DeveloperActivityEvent]] = defaultdict(list)
        for event in events:
            by_dev[event.developer_id].append(event)

        source_switches = 0
        tag_switches = 0
        for dev_events in by_dev.values():
            for prev, curr in zip(dev_events, dev_events[1:]):
                if prev.source != curr.source:
                    source_switches += 1
                prev_tag = prev.activity_details.get("context_tag")
                curr_tag = curr.activity_details.get("context_tag")
                if (
                    isinstance(prev_tag, str)
                    and isinstance(curr_tag, str)
                    and prev_tag.strip()
                    and curr_tag.strip()
                    and prev_tag.strip() != curr_tag.strip()
                ):
                    tag_switches += 1

        total_count = len(events)
        return ContextSwitchingAnalyticsResponse(
            total_events=total_count,
            observed_source_switches=source_switches,
            observed_context_tag_switches=tag_switches,
            context_switch_rate=(
                round(source_switches / total_count, 4) if total_count else 0.0
            ),
            pending_metrics=[
                "task_resumption_latency",
                "unplanned_switching_ratio",
            ],
            note="Observed chronological source and context_tag transitions; latency metrics remain pending.",
            storage_mode=self.repository.storage_mode,
        )

    def get_interruption_analytics(
        self,
        *,
        developer_id: str | None = None,
        source: ActivitySource | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> InterruptionAnalyticsResponse:
        """Compute interruption counts, source distribution, and daily trend."""
        events = self._fetch_filtered_events(
            developer_id=developer_id,
            source=source,
            start_date=start_date,
            end_date=end_date,
        )

        interruptions_by_source: Counter[str] = Counter()
        daily_buckets: dict[str, dict[str, int]] = defaultdict(
            lambda: {"interruption_count": 0, "total_events": 0}
        )
        interruption_count = 0
        interruption_duration_sec = 0

        for event in events:
            day_key = _ensure_utc(event.timestamp).date().isoformat()
            daily_buckets[day_key]["total_events"] += 1
            if _extract_is_interruption(event) is True:
                interruption_count += 1
                interruption_duration_sec += _extract_duration_sec(event)
                interruptions_by_source[event.source.value] += 1
                daily_buckets[day_key]["interruption_count"] += 1

        total_count = len(events)
        trend = [
            DailyInterruptionPoint(date=day, **stats)
            for day, stats in sorted(daily_buckets.items())
        ]

        return InterruptionAnalyticsResponse(
            total_events=total_count,
            interruption_count=interruption_count,
            interruption_percentage=(
                round((interruption_count * 100.0) / total_count, 2)
                if total_count
                else 0.0
            ),
            interruption_duration_sec=interruption_duration_sec,
            interruption_duration_minutes=round(interruption_duration_sec / 60.0, 2),
            interruptions_by_source=dict(interruptions_by_source),
            daily_interruption_trend=trend,
            storage_mode=self.repository.storage_mode,
        )


analytics_service = AnalyticsService()
