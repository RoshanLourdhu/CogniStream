"""Centralized cross-component data contract validation for CogniStream.

Aligns:
- Sam's Activity Simulator (`origin/sam`) -> `DeveloperActivityEvent`
- Roshan's FastAPI Backend (`origin/roshan`) -> Analytics API responses
- Nisha's Polars Analytics (`origin/nisha`) -> Canonical classification & metric notes
- Navya's React Frontend (`origin/navya`) -> `analyticsAdapter.js` expectations
"""

from typing import Any

from pydantic import BaseModel

from app.core.event_classification import CanonicalEventType, classify_event_type
from app.models.activity import DeveloperActivityEvent
from app.models.analytics import (
    ActivitySummaryResponse,
    CodingSessionsAnalyticsResponse,
    ContextSwitchingAnalyticsResponse,
    DeveloperActivityAnalyticsResponse,
    FocusAnalyticsResponse,
    InterruptionAnalyticsResponse,
)
from app.services.event_normalizer import normalize_simulator_event

ANALYTICS_RESPONSE_MODELS: dict[str, type[BaseModel]] = {
    "summary": ActivitySummaryResponse,
    "developer": DeveloperActivityAnalyticsResponse,
    "focus": FocusAnalyticsResponse,
    "context-switching": ContextSwitchingAnalyticsResponse,
    "interruptions": InterruptionAnalyticsResponse,
    "sessions": CodingSessionsAnalyticsResponse,
}

# Authoritative cross-component metric notes (preserving component differences).
METRIC_CONTRACT_NOTES: dict[str, str] = {
    "coding_classification": (
        "Backend canonical classification maps both Sam's `active_coding` and "
        "Nisha's `coding` to canonical `coding`."
    ),
    "context_switching": (
        "Backend `/analytics/context-switching` reports observed `source` and "
        "`context_tag` transitions; Nisha's Polars module defines context switches "
        "as consecutive `category` changes."
    ),
    "coding_sessions": (
        "Backend `/analytics/sessions` merges overlapping `[timestamp, timestamp + duration_sec]` "
        "intervals for `duration_seconds` (excluding idle gaps) and reports wall-clock "
        "`elapsed_span_seconds` separately."
    ),
}


def validate_simulator_event_contract(
    raw_event: dict[str, Any],
) -> tuple[DeveloperActivityEvent, CanonicalEventType]:
    """Validate and normalize a simulator event against the backend event contract."""
    normalized = normalize_simulator_event(raw_event)
    canonical = classify_event_type(normalized.event_type)
    return normalized, canonical


def validate_analytics_response_contract(
    endpoint_key: str,
    payload: dict[str, Any],
) -> BaseModel:
    """Validate an analytics API payload against its Pydantic response contract."""
    model_cls = ANALYTICS_RESPONSE_MODELS.get(endpoint_key)
    if model_cls is None:
        supported = ", ".join(sorted(ANALYTICS_RESPONSE_MODELS))
        raise ValueError(
            f"Unknown analytics endpoint key '{endpoint_key}'. Supported: {supported}."
        )
    return model_cls.model_validate(payload)
