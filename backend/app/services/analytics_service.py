"""Service layer for computing developer analytics from ActivityRepository."""

from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status

from app.core.config import settings
from app.core.event_classification import (
    CanonicalEventType,
    classify_event_type,
    is_eligible_coding_event,
)
from app.core.exceptions import InvalidDateRangeError
from app.models.activity import ActivitySource, DeveloperActivityEvent
from app.models.analytics import (
    ActivitySummaryResponse,
    AnalyticsAppliedFilters,
    CodingSessionDetail,
    CodingSessionsAnalyticsResponse,
    ContextSwitchingAnalyticsResponse,
    DailyAggregate,
    DailyContextSwitchPoint,
    DailyInterruptionPoint,
    DailySessionMetric,
    DeveloperActivityAnalyticsResponse,
    DeveloperTrendComparison,
    FocusAnalyticsResponse,
    HistoricalTrendsResponse,
    InterruptionAnalyticsResponse,
    ObservationPeriod,
    TimelineEntry,
    TrendAppliedFilters,
    TrendBucketPoint,
    TrendGranularity,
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
    category = event.activity_details.get("category")
    return is_eligible_coding_event(
        event_type=event.event_type,
        category=category if isinstance(category, str) else None,
        is_interruption=_extract_is_interruption(event),
    )


def _is_interruption_event(event: DeveloperActivityEvent) -> bool:
    explicit = _extract_is_interruption(event)
    if explicit is not None:
        return explicit
    return classify_event_type(event.event_type) == CanonicalEventType.INTERRUPTION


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


def merge_active_intervals(
    intervals: list[tuple[datetime, datetime]],
) -> int:
    """Merge overlapping [start, end] intervals and return total active seconds."""
    if not intervals:
        return 0
    ordered = sorted(intervals, key=lambda pair: (pair[0], pair[1]))
    merged_start, merged_end = ordered[0]
    total_seconds = 0

    for start, end in ordered[1:]:
        if start <= merged_end:
            if end > merged_end:
                merged_end = end
        else:
            total_seconds += int((merged_end - merged_start).total_seconds())
            merged_start, merged_end = start, end

    total_seconds += int((merged_end - merged_start).total_seconds())
    return max(0, total_seconds)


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
        limit: int | None = 5000,
    ) -> list[DeveloperActivityEvent]:
        start_utc, end_utc = validate_date_range(start_date, end_date)
        events = self.repository.list_events(
            developer_id=developer_id,
            source=source,
            start_date=start_utc,
            end_date=end_utc,
            limit=limit,
        )

        events.sort(key=lambda e: _ensure_utc(e.timestamp))
        events = deduplicate_events(events)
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
            has_data=len(events) > 0,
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
            applied_filters=AnalyticsAppliedFilters(
                developer_id=developer_id,
                source=source.value if source else None,
                start_date=_ensure_utc(start_date) if start_date else None,
                end_date=_ensure_utc(end_date) if end_date else None,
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
            has_data=len(events) > 0,
            developer_id=cleaned_id,
            total_events=len(events),
            total_duration_sec=total_duration_sec,
            total_duration_minutes=round(total_duration_sec / 60.0, 2),
            source_distribution=dict(source_dist),
            activity_type_distribution=dict(type_dist),
            daily_aggregates=daily_aggregates,
            timeline=timeline[:limit],
            applied_filters=AnalyticsAppliedFilters(
                developer_id=cleaned_id,
                source=source.value if source else None,
                start_date=_ensure_utc(start_date) if start_date else None,
                end_date=_ensure_utc(end_date) if end_date else None,
            ),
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
            has_data=total_count > 0,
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
            applied_filters=AnalyticsAppliedFilters(
                developer_id=developer_id,
                start_date=_ensure_utc(start_date) if start_date else None,
                end_date=_ensure_utc(end_date) if end_date else None,
            ),
            storage_mode=self.repository.storage_mode,
        )

    def get_context_switching_analytics(
        self,
        *,
        developer_id: str | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> ContextSwitchingAnalyticsResponse:
        """Compute observed category/source/context-tag transitions and estimated tax."""
        events = self._fetch_filtered_events(
            developer_id=developer_id,
            start_date=start_date,
            end_date=end_date,
        )

        # Deterministic tie-breaking on identical timestamps via (timestamp, event_id)
        ordered_events = sorted(
            events,
            key=lambda e: (_ensure_utc(e.timestamp), e.event_id),
        )

        eligible: list[DeveloperActivityEvent] = []
        for event in ordered_events:
            cat_raw = event.activity_details.get("category")
            cat_norm = cat_raw.strip().lower() if isinstance(cat_raw, str) else ""
            if (
                classify_event_type(event.event_type) == CanonicalEventType.IDLE
                or cat_norm == "idle"
            ):
                continue
            eligible.append(event)

        by_dev: dict[str, list[DeveloperActivityEvent]] = defaultdict(list)
        for event in eligible:
            by_dev[event.developer_id].append(event)

        category_switches = 0
        source_switches = 0
        tag_switches = 0
        category_dist: Counter[str] = Counter()
        switches_by_dev: Counter[str] = Counter()
        daily_buckets: dict[str, dict[str, int]] = defaultdict(
            lambda: {"category_switches": 0, "source_switches": 0, "total_events": 0}
        )
        total_observation_seconds = 0.0

        for dev_id in sorted(by_dev):
            dev_events = by_dev[dev_id]
            first_ts = _ensure_utc(dev_events[0].timestamp)
            last_ts = _ensure_utc(dev_events[-1].timestamp)
            total_observation_seconds += max(0.0, (last_ts - first_ts).total_seconds())

            first_day = first_ts.date().isoformat()
            daily_buckets[first_day]["total_events"] += 1

            for prev, curr in zip(dev_events, dev_events[1:]):
                curr_day = _ensure_utc(curr.timestamp).date().isoformat()
                daily_buckets[curr_day]["total_events"] += 1

                if prev.source != curr.source:
                    source_switches += 1
                    daily_buckets[curr_day]["source_switches"] += 1

                prev_cat = prev.activity_details.get("category")
                curr_cat = curr.activity_details.get("category")
                if (
                    isinstance(prev_cat, str)
                    and isinstance(curr_cat, str)
                    and prev_cat.strip()
                    and curr_cat.strip()
                    and prev_cat.strip().lower() != curr_cat.strip().lower()
                ):
                    curr_cat_norm = curr_cat.strip().lower()
                    category_switches += 1
                    category_dist[curr_cat_norm] += 1
                    switches_by_dev[dev_id] += 1
                    daily_buckets[curr_day]["category_switches"] += 1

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
        obs_hours = total_observation_seconds / 3600.0
        switches_per_hour = (
            round(category_switches / obs_hours, 2) if obs_hours > 0.0 else 0.0
        )
        tax_per_switch = settings.context_switch_tax_seconds
        estimated_tax_sec = category_switches * tax_per_switch

        daily_points = [
            DailyContextSwitchPoint(date=day, **stats)
            for day, stats in sorted(daily_buckets.items())
        ]

        return ContextSwitchingAnalyticsResponse(
            has_data=total_count > 0,
            total_events=total_count,
            eligible_events=len(eligible),
            total_context_switches=category_switches,
            observed_category_switches=category_switches,
            observed_source_switches=source_switches,
            observed_context_tag_switches=tag_switches,
            context_switch_rate=(
                round(source_switches / total_count, 4) if total_count else 0.0
            ),
            context_switches_per_hour=switches_per_hour,
            estimated_switch_tax_seconds=estimated_tax_sec,
            estimated_switch_tax_minutes=round(estimated_tax_sec / 60.0, 2),
            tax_estimation_assumption=(
                f"Estimated heuristic: {tax_per_switch} seconds per category context switch "
                "(not a measured cognitive recovery duration)."
            ),
            switch_definition=(
                "Consecutive per-developer category changes across non-idle events ordered "
                "deterministically by (timestamp, event_id); source and context_tag "
                "transitions are reported separately."
            ),
            category_switch_distribution=dict(category_dist),
            switches_by_developer=dict(switches_by_dev),
            daily_context_switches=daily_points,
            pending_metrics=[
                "task_resumption_latency",
                "unplanned_switching_ratio",
            ],
            note="Observed category/source/context_tag transitions; estimated tax uses heuristic constant.",
            applied_filters=AnalyticsAppliedFilters(
                developer_id=developer_id,
                start_date=_ensure_utc(start_date) if start_date else None,
                end_date=_ensure_utc(end_date) if end_date else None,
            ),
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
            if _is_interruption_event(event):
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
            has_data=total_count > 0,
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
            applied_filters=AnalyticsAppliedFilters(
                developer_id=developer_id,
                source=source.value if source else None,
                start_date=_ensure_utc(start_date) if start_date else None,
                end_date=_ensure_utc(end_date) if end_date else None,
            ),
            storage_mode=self.repository.storage_mode,
        )

    def get_coding_sessions_analytics(
        self,
        *,
        developer_id: str | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        session_gap_seconds: int | None = None,
        limit: int = 100,
    ) -> CodingSessionsAnalyticsResponse:
        """Identify coding sessions per developer and compute session statistics."""
        gap_threshold = (
            session_gap_seconds
            if session_gap_seconds is not None
            else settings.coding_session_gap_seconds
        )
        if gap_threshold <= 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="session_gap_seconds must be a positive integer.",
            )

        events = self._fetch_filtered_events(
            developer_id=developer_id,
            start_date=start_date,
            end_date=end_date,
        )

        by_dev: dict[str, list[DeveloperActivityEvent]] = defaultdict(list)
        for event in events:
            by_dev[event.developer_id].append(event)

        identified_sessions: list[CodingSessionDetail] = []
        sessions_by_dev: Counter[str] = Counter()
        daily_counts: Counter[str] = Counter()
        daily_durations: Counter[str] = Counter()

        for dev_id in sorted(by_dev):
            dev_events = by_dev[dev_id]
            current_group: list[DeveloperActivityEvent] = []
            current_max_end: datetime | None = None
            session_index = 0

            def _finalize_group() -> None:
                nonlocal session_index
                if not current_group:
                    return
                session_index += 1
                intervals = [
                    (
                        _ensure_utc(item.timestamp),
                        _ensure_utc(item.timestamp)
                        + timedelta(seconds=_extract_duration_sec(item)),
                    )
                    for item in current_group
                ]
                sess_start = min(start for start, _ in intervals)
                sess_end = max(end for _, end in intervals)
                active_sec = merge_active_intervals(intervals)
                elapsed_sec = max(0, int((sess_end - sess_start).total_seconds()))

                detail = CodingSessionDetail(
                    session_id=f"{dev_id}_{session_index}",
                    developer_id=dev_id,
                    session_start=sess_start,
                    session_end=sess_end,
                    duration_seconds=active_sec,
                    elapsed_span_seconds=elapsed_sec,
                    event_count=len(current_group),
                )
                identified_sessions.append(detail)
                sessions_by_dev[dev_id] += 1
                day_key = sess_start.date().isoformat()
                daily_counts[day_key] += 1
                daily_durations[day_key] += active_sec

            for event in dev_events:
                if not _is_focus_event(event):
                    _finalize_group()
                    current_group = []
                    current_max_end = None
                    continue

                ev_start = _ensure_utc(event.timestamp)
                ev_end = ev_start + timedelta(seconds=_extract_duration_sec(event))

                if current_group and current_max_end is not None:
                    gap_sec = (ev_start - current_max_end).total_seconds()
                    if gap_sec > gap_threshold:
                        _finalize_group()
                        current_group = []
                        current_max_end = None

                current_group.append(event)
                if current_max_end is None or ev_end > current_max_end:
                    current_max_end = ev_end

            _finalize_group()

        identified_sessions.sort(key=lambda s: s.session_start)
        total_sessions = len(identified_sessions)
        total_sec = sum(s.duration_seconds for s in identified_sessions)
        durations_min = [s.duration_seconds / 60.0 for s in identified_sessions]

        daily_coding_duration = [
            DailySessionMetric(
                date=day,
                session_count=daily_counts[day],
                coding_duration_seconds=daily_durations[day],
                coding_duration_minutes=round(daily_durations[day] / 60.0, 2),
            )
            for day in sorted(daily_counts)
        ]

        return CodingSessionsAnalyticsResponse(
            has_data=total_sessions > 0,
            session_definition=(
                "Operationally identified sequence of eligible uninterrupted coding "
                "events per developer where inactivity gaps do not exceed the threshold "
                "(not a direct measurement of psychological flow state)."
            ),
            session_gap_threshold_seconds=gap_threshold,
            duration_methodology=(
                "Merged non-overlapping active event intervals [timestamp, timestamp + duration_sec]; "
                "overlapping intervals are not double-counted and idle gaps are excluded."
            ),
            total_coding_sessions=total_sessions,
            total_coding_duration_seconds=total_sec,
            total_coding_duration_minutes=round(total_sec / 60.0, 2),
            average_session_duration_minutes=(
                round(sum(durations_min) / total_sessions, 2) if total_sessions else 0.0
            ),
            longest_session_duration_minutes=(
                round(max(durations_min), 2) if durations_min else 0.0
            ),
            shortest_session_duration_minutes=(
                round(min(durations_min), 2) if durations_min else 0.0
            ),
            sessions_by_developer=dict(sessions_by_dev),
            daily_session_count=dict(sorted(daily_counts.items())),
            daily_coding_duration=daily_coding_duration,
            sessions=identified_sessions[:limit],
            applied_filters=AnalyticsAppliedFilters(
                developer_id=developer_id,
                start_date=_ensure_utc(start_date) if start_date else None,
                end_date=_ensure_utc(end_date) if end_date else None,
            ),
            storage_mode=self.repository.storage_mode,
        )

    @staticmethod
    def _bucket_key(ts: datetime, granularity: TrendGranularity) -> str:
        utc_date = _ensure_utc(ts).date()
        if granularity == TrendGranularity.WEEKLY:
            return (utc_date - timedelta(days=utc_date.weekday())).isoformat()
        return utc_date.isoformat()

    def get_historical_trends(
        self,
        *,
        developer_id: str | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        granularity: TrendGranularity = TrendGranularity.DAILY,
        limit: int = 90,
    ) -> HistoricalTrendsResponse:
        """Compute daily or weekly historical trends and per-developer comparisons."""
        events = self._fetch_filtered_events(
            developer_id=developer_id,
            start_date=start_date,
            end_date=end_date,
        )

        start_utc = _ensure_utc(start_date) if start_date else None
        end_utc = _ensure_utc(end_date) if end_date else None
        applied = TrendAppliedFilters(
            developer_id=developer_id,
            start_date=start_utc,
            end_date=end_utc,
            granularity=granularity,
        )

        if not events:
            return HistoricalTrendsResponse(
                has_data=False,
                granularity=granularity,
                total_events=0,
                total_buckets=0,
                focus_session_frequency_change=None,
                daily_trends=[],
                trends=[],
                developer_comparisons=[],
                measured_vs_estimated_note=(
                    "Event counts, active coding durations, and switch counts are measured from stored events; "
                    "context-switch tax is a heuristic estimate. Event volume does not measure productivity or burnout."
                ),
                applied_filters=applied,
                storage_mode=self.repository.storage_mode,
            )

        sessions_resp = self.get_coding_sessions_analytics(
            developer_id=developer_id,
            start_date=start_date,
            end_date=end_date,
            limit=1000,
        )
        cs_resp = self.get_context_switching_analytics(
            developer_id=developer_id,
            start_date=start_date,
            end_date=end_date,
        )

        bucket_stats: dict[str, dict[str, Any]] = defaultdict(
            lambda: {
                "total_events": 0,
                "coding_events": 0,
                "communication_events": 0,
                "interruption_events": 0,
                "focus_sessions": 0,
                "active_coding_duration_seconds": 0,
                "context_switches": 0,
                "timestamps": [],
            }
        )
        dev_stats: dict[str, dict[str, Any]] = defaultdict(
            lambda: {
                "total_events": 0,
                "coding_events": 0,
                "communication_events": 0,
                "interruption_events": 0,
                "focus_sessions": 0,
                "active_coding_duration_seconds": 0,
                "context_switches": 0,
            }
        )

        for event in events:
            key = self._bucket_key(event.timestamp, granularity)
            b = bucket_stats[key]
            d = dev_stats[event.developer_id]

            b["total_events"] += 1
            b["timestamps"].append(_ensure_utc(event.timestamp))
            d["total_events"] += 1

            canonical = classify_event_type(event.event_type)
            if _is_focus_event(event):
                b["coding_events"] += 1
                d["coding_events"] += 1
            if canonical == CanonicalEventType.COMMUNICATION:
                b["communication_events"] += 1
                d["communication_events"] += 1
            if _is_interruption_event(event):
                b["interruption_events"] += 1
                d["interruption_events"] += 1

        for sess in sessions_resp.sessions:
            key = self._bucket_key(sess.session_start, granularity)
            bucket_stats[key]["focus_sessions"] += 1
            bucket_stats[key]["active_coding_duration_seconds"] += sess.duration_seconds
            dev_stats[sess.developer_id]["focus_sessions"] += 1
            dev_stats[sess.developer_id]["active_coding_duration_seconds"] += sess.duration_seconds

        for cs_day in cs_resp.daily_context_switches:
            day_dt = datetime.fromisoformat(f"{cs_day.date}T00:00:00+00:00")
            key = self._bucket_key(day_dt, granularity)
            bucket_stats[key]["context_switches"] += cs_day.category_switches

        for dev_id, sw_count in cs_resp.switches_by_developer.items():
            dev_stats[dev_id]["context_switches"] = sw_count

        tax_per_switch = settings.context_switch_tax_seconds
        trend_points: list[TrendBucketPoint] = []
        for key in sorted(bucket_stats)[:limit]:
            raw_b = bucket_stats[key]
            ts_list = raw_b["timestamps"]
            obs_hours = (
                max(0.0, (max(ts_list) - min(ts_list)).total_seconds() / 3600.0)
                if len(ts_list) >= 2
                else 0.0
            )
            coding_sec = raw_b["active_coding_duration_seconds"]
            coding_min = round(coding_sec / 60.0, 2)
            sess_count = raw_b["focus_sessions"]
            switches = raw_b["context_switches"]
            tax_sec = switches * tax_per_switch

            trend_points.append(
                TrendBucketPoint(
                    date=key,
                    total_events=raw_b["total_events"],
                    coding_events=raw_b["coding_events"],
                    communication_events=raw_b["communication_events"],
                    interruption_events=raw_b["interruption_events"],
                    focus_sessions=sess_count,
                    active_coding_duration_seconds=coding_sec,
                    active_coding_duration_minutes=coding_min,
                    average_session_duration_minutes=(
                        round(coding_min / sess_count, 2) if sess_count > 0 else 0.0
                    ),
                    context_switches=switches,
                    context_switches_per_hour=(
                        round(switches / obs_hours, 2) if obs_hours > 0.0 else 0.0
                    ),
                    estimated_switch_tax_seconds=tax_sec,
                    estimated_switch_tax_minutes=round(tax_sec / 60.0, 2),
                )
            )

        freq_change: float | None = None
        if len(trend_points) >= 2:
            freq_change = float(
                trend_points[-1].focus_sessions - trend_points[0].focus_sessions
            )

        dev_comparisons = [
            DeveloperTrendComparison(
                developer_id=dev_id,
                total_events=stats["total_events"],
                coding_events=stats["coding_events"],
                communication_events=stats["communication_events"],
                interruption_events=stats["interruption_events"],
                focus_sessions=stats["focus_sessions"],
                active_coding_duration_minutes=round(
                    stats["active_coding_duration_seconds"] / 60.0, 2
                ),
                context_switches=stats["context_switches"],
            )
            for dev_id, stats in sorted(dev_stats.items())
        ]

        return HistoricalTrendsResponse(
            has_data=True,
            granularity=granularity,
            total_events=len(events),
            total_buckets=len(trend_points),
            focus_session_frequency_change=freq_change,
            daily_trends=trend_points if granularity == TrendGranularity.DAILY else [],
            trends=trend_points,
            developer_comparisons=dev_comparisons,
            measured_vs_estimated_note=(
                f"Event counts, active coding durations, and switch counts are measured from stored events; "
                f"context-switch tax is a heuristic estimate ({tax_per_switch}s/switch). "
                "Event volume does not measure productivity or burnout."
            ),
            applied_filters=applied,
            storage_mode=self.repository.storage_mode,
        )


analytics_service = AnalyticsService()
