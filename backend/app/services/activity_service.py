"""Business logic for ingesting and retrieving developer activity events.

Note: Events are currently held in memory for the lifetime of the running
application process. Persistent storage (e.g., ClickHouse) will be integrated
in a later milestone.
"""

from datetime import datetime, timezone

from app.core.exceptions import DuplicateActivityError
from app.models.activity import (
    ActivityIngestResponse,
    ActivityListResponse,
    DeveloperActivityEvent,
)

SESSION_STORAGE_MODE = "in-memory (session-only)"
SESSION_STORAGE_NOTE = (
    "Events are stored in memory for the current application session only "
    "and are not persisted across restarts."
)


class ActivityService:
    """In-memory session service for developer activity events."""

    def __init__(self) -> None:
        self._activities: list[DeveloperActivityEvent] = []
        self._seen_event_ids: set[str] = set()

    def ingest_activity(self, event: DeveloperActivityEvent) -> ActivityIngestResponse:
        """Record a validated developer activity event if its event_id is unique."""
        if event.event_id in self._seen_event_ids:
            raise DuplicateActivityError(event.event_id)

        self._seen_event_ids.add(event.event_id)
        self._activities.append(event)
        return ActivityIngestResponse(
            status="accepted",
            message="Developer activity event accepted for current session.",
            event_id=event.event_id,
            received_at=datetime.now(timezone.utc),
            storage_mode=SESSION_STORAGE_MODE,
            event=event,
        )

    def list_activities(self) -> ActivityListResponse:
        """Return all activity events received during the current session."""
        activities_copy = list(self._activities)
        return ActivityListResponse(
            count=len(activities_copy),
            storage_mode=SESSION_STORAGE_MODE,
            note=SESSION_STORAGE_NOTE,
            activities=activities_copy,
        )

    def clear(self) -> None:
        """Clear in-memory session activities and seen IDs (primarily for testing)."""
        self._activities.clear()
        self._seen_event_ids.clear()


activity_service = ActivityService()
