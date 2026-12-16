"""Business logic for ingesting and retrieving developer activity events.

Note: Events are currently held in memory for the lifetime of the running
application process. Persistent storage (e.g., ClickHouse) will be integrated
in a later milestone.
"""

from datetime import datetime, timezone
from typing import Any

from app.core.exceptions import DuplicateActivityError
from app.models.activity import (
    ActivityIngestResponse,
    ActivityListResponse,
    DeveloperActivityEvent,
)
from app.services.event_normalizer import (
    EventNormalizationError,
    normalize_simulator_event,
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

    def ingest_simulator_event(self, raw_event: dict[str, Any]) -> ActivityIngestResponse:
        """Normalize a raw simulator event and ingest it into the current session."""
        normalized_event = normalize_simulator_event(raw_event)
        return self.ingest_activity(normalized_event)

    def ingest_simulator_batch(
        self,
        raw_events: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Normalize and ingest a batch of simulator events, reporting per-item outcomes."""
        ingested_ids: list[str] = []
        duplicate_ids: list[str] = []
        errors: list[dict[str, Any]] = []

        for idx, raw_event in enumerate(raw_events):
            try:
                result = self.ingest_simulator_event(raw_event)
                ingested_ids.append(result.event_id)
            except DuplicateActivityError as exc:
                duplicate_ids.append(exc.event_id)
            except EventNormalizationError as exc:
                errors.append({"index": idx, "error": str(exc)})

        return {
            "total": len(raw_events),
            "ingested_count": len(ingested_ids),
            "duplicate_count": len(duplicate_ids),
            "failed_count": len(errors),
            "ingested_event_ids": ingested_ids,
            "duplicate_event_ids": duplicate_ids,
            "errors": errors,
        }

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
