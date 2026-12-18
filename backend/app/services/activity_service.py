"""Business logic for ingesting and retrieving developer activity events."""

from datetime import datetime, timezone
from typing import Any

from app.core.exceptions import DuplicateActivityError
from app.models.activity import (
    ActivityIngestResponse,
    ActivityListResponse,
    ActivitySource,
    DeveloperActivityEvent,
)
from app.repositories.activity_repository import (
    ActivityRepository,
    create_activity_repository,
)
from app.services.event_normalizer import (
    EventNormalizationError,
    normalize_simulator_event,
)


class ActivityService:
    """Service layer delegating activity persistence to an ActivityRepository."""

    def __init__(self, repository: ActivityRepository | None = None) -> None:
        self._repository: ActivityRepository = repository or create_activity_repository()

    @property
    def repository(self) -> ActivityRepository:
        """Expose the active repository adapter."""
        return self._repository

    def ingest_activity(self, event: DeveloperActivityEvent) -> ActivityIngestResponse:
        """Persist a validated developer activity event if its event_id is unique."""
        stored_event = self._repository.insert_event(event)
        return ActivityIngestResponse(
            status="accepted",
            message="Developer activity event accepted for current session.",
            event_id=stored_event.event_id,
            received_at=datetime.now(timezone.utc),
            storage_mode=self._repository.storage_mode,
            event=stored_event,
        )

    def ingest_simulator_event(self, raw_event: dict[str, Any]) -> ActivityIngestResponse:
        """Normalize a raw simulator event and ingest it through the repository."""
        normalized_event = normalize_simulator_event(raw_event)
        return self.ingest_activity(normalized_event)

    def ingest_simulator_batch(
        self,
        raw_events: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Normalize and ingest a batch of simulator events, reporting per-item outcomes."""
        normalized_batch: list[DeveloperActivityEvent] = []
        duplicate_ids: list[str] = []
        errors: list[dict[str, Any]] = []
        seen_in_batch: set[str] = set()

        for idx, raw_event in enumerate(raw_events):
            try:
                normalized_event = normalize_simulator_event(raw_event)
            except EventNormalizationError as exc:
                errors.append({"index": idx, "error": str(exc)})
                continue

            if normalized_event.event_id in seen_in_batch or self._repository.exists(
                normalized_event.event_id
            ):
                duplicate_ids.append(normalized_event.event_id)
                continue

            seen_in_batch.add(normalized_event.event_id)
            normalized_batch.append(normalized_event)

        inserted = self._repository.insert_batch(normalized_batch)
        ingested_ids = [event.event_id for event in inserted]

        return {
            "total": len(raw_events),
            "ingested_count": len(ingested_ids),
            "duplicate_count": len(duplicate_ids),
            "failed_count": len(errors),
            "ingested_event_ids": ingested_ids,
            "duplicate_event_ids": duplicate_ids,
            "errors": errors,
        }

    def list_activities(
        self,
        *,
        developer_id: str | None = None,
        source: ActivitySource | None = None,
        limit: int | None = None,
    ) -> ActivityListResponse:
        """Return activity events from the configured repository with optional filters."""
        activities = self._repository.list_events(
            developer_id=developer_id,
            source=source,
            limit=limit,
        )
        return ActivityListResponse(
            count=len(activities),
            storage_mode=self._repository.storage_mode,
            note=self._repository.storage_note,
            activities=activities,
        )

    def clear(self) -> None:
        """Clear repository state (supported by in-memory adapter for testing)."""
        self._repository.clear()


activity_service = ActivityService()
