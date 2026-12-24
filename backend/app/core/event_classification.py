"""Centralized canonical activity event classification for CogniStream.

Provides a single authoritative mapping from source-specific event_type strings
(such as Sam's `active_coding` or Nisha's `coding`) to canonical event types
without altering source identifiers, categories, or explicit interruption flags.
"""

from dataclasses import dataclass
from enum import Enum


class CanonicalEventType(str, Enum):
    """Canonical activity event types supported across CogniStream."""

    CODING = "coding"
    COMMUNICATION = "communication"
    INTERRUPTION = "interruption"
    IDLE = "idle"
    BLOCKER = "blocker"
    PULL_REQUEST = "pull_request"
    OTHER = "other"


EVENT_TYPE_ALIAS_MAP: dict[str, CanonicalEventType] = {
    "coding": CanonicalEventType.CODING,
    "active_coding": CanonicalEventType.CODING,
    "communication": CanonicalEventType.COMMUNICATION,
    "message": CanonicalEventType.COMMUNICATION,
    "slack_message_thread": CanonicalEventType.COMMUNICATION,
    "interruption": CanonicalEventType.INTERRUPTION,
    "idle": CanonicalEventType.IDLE,
    "idle_period": CanonicalEventType.IDLE,
    "blocker": CanonicalEventType.BLOCKER,
    "issue_blocker_flagged": CanonicalEventType.BLOCKER,
    "pull_request": CanonicalEventType.PULL_REQUEST,
    "pull_request_opened": CanonicalEventType.PULL_REQUEST,
    "pr_opened": CanonicalEventType.PULL_REQUEST,
    "pr_review": CanonicalEventType.PULL_REQUEST,
    "pr_merged": CanonicalEventType.PULL_REQUEST,
}


@dataclass(frozen=True)
class EventClassification:
    """Result of classifying an activity event while preserving original values."""

    canonical_event_type: CanonicalEventType
    original_event_type: str | None
    category: str | None
    is_interruption: bool | None


def classify_event_type(raw_event_type: str | None) -> CanonicalEventType:
    """Map an incoming event_type string to its CanonicalEventType.

    Unknown, empty, or missing event types safely resolve to `CanonicalEventType.OTHER`.
    """
    if not isinstance(raw_event_type, str):
        return CanonicalEventType.OTHER
    normalized = raw_event_type.strip().lower()
    if not normalized:
        return CanonicalEventType.OTHER
    return EVENT_TYPE_ALIAS_MAP.get(normalized, CanonicalEventType.OTHER)


def classify_activity_event(
    *,
    event_type: str | None,
    category: str | None = None,
    is_interruption: bool | None = None,
) -> EventClassification:
    """Classify an event without mutating inputs or inferring interruptions from communication."""
    original = event_type.strip() if isinstance(event_type, str) and event_type.strip() else None
    clean_category = (
        category.strip().lower()
        if isinstance(category, str) and category.strip()
        else None
    )
    return EventClassification(
        canonical_event_type=classify_event_type(event_type),
        original_event_type=original,
        category=clean_category,
        is_interruption=is_interruption if isinstance(is_interruption, bool) else None,
    )


def is_eligible_coding_event(
    *,
    event_type: str | None,
    category: str | None = None,
    is_interruption: bool | None = None,
) -> bool:
    """Return True when an event represents uninterrupted coding/deep-work activity."""
    if is_interruption is True:
        return False
    canonical = classify_event_type(event_type)
    if canonical == CanonicalEventType.CODING:
        return True
    if isinstance(category, str) and category.strip().lower() == "deep_work":
        return True
    return False
