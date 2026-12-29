"""Reusable Activity Data Quality and Analytics Integrity Engine."""

from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any

from pydantic import ValidationError

from app.core.event_classification import CanonicalEventType, classify_event_type
from app.models.activity import ActivitySource, DeveloperActivityEvent
from app.models.analytics import (
    AnalyticsAppliedFilters,
    DataQualityIssue,
    DataQualityResponse,
    EventQualityBreakdown,
)
from app.repositories.activity_repository import ActivityRepository
from app.services.activity_service import activity_service
from app.services.analytics_service import validate_date_range
from app.services.event_normalizer import (
    EventNormalizationError,
    normalize_simulator_event,
)

DEFAULT_FUTURE_TOLERANCE_SECONDS = 300
UNUSUAL_DURATION_THRESHOLD_SECONDS = 28800  # 8 hours

SCORE_METHODOLOGY = (
    "Heuristic score = max(0, (valid_events / total_events - min(0.5, (warning_events / total_events) * 0.25)) * 100). "
    "Returns null when total_events == 0. Measures structural/logical data quality only, not cognitive state."
)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _parse_event_for_quality(raw: Any) -> tuple[DeveloperActivityEvent | None, bool, str | None]:
    """Validate raw dict or DeveloperActivityEvent without mutating caller input.

    Returns (event_or_None, had_naive_timestamp, error_code_if_invalid).
    """
    if isinstance(raw, DeveloperActivityEvent):
        return raw, raw.timestamp.tzinfo is None, None

    if not isinstance(raw, dict):
        return None, False, "invalid_payload"

    raw_ts = raw.get("timestamp")
    had_naive_ts = False
    if isinstance(raw_ts, datetime) and raw_ts.tzinfo is None:
        had_naive_ts = True
    elif isinstance(raw_ts, str):
        ts_str = raw_ts.strip()
        if ts_str and not (
            ts_str.endswith("Z")
            or ts_str.endswith("z")
            or "+" in ts_str[10:]
            or "-" in ts_str[10:]
        ):
            had_naive_ts = True

    try:
        if "application" in raw and raw.get("source") in {s.value for s in ActivitySource}:
            return DeveloperActivityEvent(**raw), had_naive_ts, None
        return normalize_simulator_event(raw), had_naive_ts, None
    except (ValidationError, EventNormalizationError) as exc:
        msg = str(exc).lower()
        if "timestamp" in msg:
            return None, had_naive_ts, "invalid_timestamp"
        if "source" in msg:
            return None, had_naive_ts, "unsupported_source"
        return None, had_naive_ts, "validation_error"


class DataQualityService:
    """Evaluates structural, temporal, and logical quality of activity events."""

    def __init__(self, repository: ActivityRepository | None = None) -> None:
        self._repository_override = repository

    @property
    def repository(self) -> ActivityRepository:
        return self._repository_override or activity_service.repository

    def assess_events(
        self,
        events: list[Any],
        *,
        future_tolerance_seconds: int = DEFAULT_FUTURE_TOLERANCE_SECONDS,
        reference_time: datetime | None = None,
        issue_limit: int = 100,
        applied_filters: AnalyticsAppliedFilters | None = None,
        storage_mode: str = "in-memory (session-only)",
    ) -> DataQualityResponse:
        """Assess quality of raw or validated activity events without mutating inputs."""
        now_utc = _ensure_utc(reference_time or datetime.now(timezone.utc))
        future_cutoff = now_utc + timedelta(seconds=max(0, future_tolerance_seconds))

        total_events = len(events)
        valid_events = 0
        invalid_events = 0
        warning_event_indices: set[int] = set()
        duplicate_events = 0
        unknown_event_types = 0
        invalid_timestamps = 0

        seen_ids: set[str] = set()
        last_end_by_dev: dict[str, datetime] = {}
        issue_counts: Counter[str] = Counter()
        by_canonical_type: Counter[str] = Counter()
        by_source: Counter[str] = Counter()
        issues: list[DataQualityIssue] = []

        def _record_issue(
            idx: int,
            event_id: str | None,
            severity: str,
            code: str,
            message: str,
        ) -> None:
            issue_counts[code] += 1
            if severity == "warning":
                warning_event_indices.add(idx)
            if len(issues) < issue_limit:
                issues.append(
                    DataQualityIssue(
                        index=idx,
                        event_id=event_id,
                        severity=severity,
                        issue_code=code,
                        message=message,
                    )
                )

        for idx, raw in enumerate(events):
            raw_event_id = (
                raw.event_id
                if isinstance(raw, DeveloperActivityEvent)
                else (
                    str(raw.get("event_id"))
                    if isinstance(raw, dict) and raw.get("event_id") is not None
                    else None
                )
            )

            parsed, had_naive_ts, err_code = _parse_event_for_quality(raw)
            if parsed is None:
                invalid_events += 1
                if err_code == "invalid_timestamp":
                    invalid_timestamps += 1
                _record_issue(
                    idx,
                    raw_event_id,
                    "error",
                    err_code or "validation_error",
                    f"Event failed validation ({err_code or 'validation_error'}).",
                )
                continue

            valid_events += 1
            by_source[parsed.source.value] += 1
            canonical = classify_event_type(parsed.event_type)
            by_canonical_type[canonical.value] += 1

            if parsed.event_id in seen_ids:
                duplicate_events += 1
                _record_issue(
                    idx,
                    parsed.event_id,
                    "warning",
                    "duplicate_event_id",
                    f"Duplicate event_id '{parsed.event_id}' detected.",
                )
            else:
                seen_ids.add(parsed.event_id)

            if canonical == CanonicalEventType.OTHER:
                unknown_event_types += 1
                _record_issue(
                    idx,
                    parsed.event_id,
                    "warning",
                    "unknown_event_type",
                    f"Unrecognized event_type '{parsed.event_type}' classified as 'other'.",
                )

            if had_naive_ts:
                _record_issue(
                    idx,
                    parsed.event_id,
                    "warning",
                    "naive_timestamp",
                    "Timestamp lacked explicit timezone offset and was normalized to UTC.",
                )

            ts_utc = _ensure_utc(parsed.timestamp)
            if ts_utc > future_cutoff:
                _record_issue(
                    idx,
                    parsed.event_id,
                    "warning",
                    "future_timestamp",
                    f"Timestamp {ts_utc.isoformat()} exceeds future tolerance.",
                )

            if not parsed.activity_details:
                _record_issue(
                    idx,
                    parsed.event_id,
                    "warning",
                    "missing_metadata",
                    "Event has empty activity_details/metadata.",
                )

            duration_sec = parsed.activity_details.get("duration_sec")
            if (
                isinstance(duration_sec, int)
                and not isinstance(duration_sec, bool)
                and duration_sec > UNUSUAL_DURATION_THRESHOLD_SECONDS
            ):
                _record_issue(
                    idx,
                    parsed.event_id,
                    "warning",
                    "unusual_duration",
                    f"Event duration ({duration_sec}s) exceeds 8 hours.",
                )

            is_int = parsed.activity_details.get("is_interruption")
            if canonical == CanonicalEventType.IDLE and is_int is True:
                _record_issue(
                    idx,
                    parsed.event_id,
                    "warning",
                    "idle_marked_as_interruption",
                    "Idle event is flagged with is_interruption=True.",
                )

            prev_end = last_end_by_dev.get(parsed.developer_id)
            if prev_end is not None and ts_utc < prev_end:
                _record_issue(
                    idx,
                    parsed.event_id,
                    "warning",
                    "overlapping_event_sequence",
                    "Event starts before previous event for this developer ended.",
                )
            dur_for_end = (
                duration_sec
                if isinstance(duration_sec, int)
                and not isinstance(duration_sec, bool)
                and duration_sec > 0
                else 0
            )
            ev_end = ts_utc + timedelta(seconds=dur_for_end)
            if prev_end is None or ev_end > prev_end:
                last_end_by_dev[parsed.developer_id] = ev_end

        warning_events = len(warning_event_indices)
        if total_events == 0:
            quality_score = None
        else:
            valid_ratio = valid_events / total_events
            warning_penalty = min(0.5, (warning_events / total_events) * 0.25)
            quality_score = round(max(0.0, (valid_ratio - warning_penalty) * 100.0), 2)

        return DataQualityResponse(
            has_data=total_events > 0,
            total_events=total_events,
            valid_events=valid_events,
            invalid_events=invalid_events,
            warning_events=warning_events,
            duplicate_events=duplicate_events,
            unknown_event_types=unknown_event_types,
            invalid_timestamps=invalid_timestamps,
            quality_score=quality_score,
            score_methodology=SCORE_METHODOLOGY,
            issue_counts=dict(issue_counts),
            breakdown=EventQualityBreakdown(
                by_canonical_type=dict(by_canonical_type),
                by_source=dict(by_source),
            ),
            validation_issues=issues,
            applied_filters=applied_filters or AnalyticsAppliedFilters(),
            storage_mode=storage_mode,
        )

    def get_repository_quality_report(
        self,
        *,
        developer_id: str | None = None,
        source: ActivitySource | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        limit: int = 100,
        future_tolerance_seconds: int = DEFAULT_FUTURE_TOLERANCE_SECONDS,
        reference_time: datetime | None = None,
    ) -> DataQualityResponse:
        """Evaluate data quality over repository events matching the applied filters."""
        start_utc, end_utc = validate_date_range(start_date, end_date)
        events = self.repository.list_events(
            developer_id=developer_id,
            source=source,
            start_date=start_utc,
            end_date=end_utc,
            limit=1000,
        )
        events.sort(key=lambda e: _ensure_utc(e.timestamp))

        return self.assess_events(
            events,
            future_tolerance_seconds=future_tolerance_seconds,
            reference_time=reference_time,
            issue_limit=limit,
            applied_filters=AnalyticsAppliedFilters(
                developer_id=developer_id,
                source=source.value if source else None,
                start_date=start_utc,
                end_date=end_utc,
            ),
            storage_mode=self.repository.storage_mode,
        )


data_quality_service = DataQualityService()
