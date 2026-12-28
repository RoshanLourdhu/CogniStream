"""Business logic for ingesting and retrieving developer activity events."""

from datetime import datetime, timezone
import time
from typing import Any
import uuid

from pydantic import ValidationError

from app.db.clickhouse import DatabaseConnectionError
from app.models.activity import (
    ActivityIngestResponse,
    ActivityListResponse,
    ActivitySource,
    BatchIngestResponse,
    BatchItemFailure,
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

    @staticmethod
    def _parse_or_normalize_event(raw_event: Any) -> DeveloperActivityEvent:
        """Validate standard API events or normalize simulator events."""
        if not isinstance(raw_event, dict):
            raise EventNormalizationError("Event payload must be a JSON object.")

        if "application" in raw_event and raw_event.get("source") in {
            s.value for s in ActivitySource
        }:
            try:
                return DeveloperActivityEvent(**raw_event)
            except ValidationError as exc:
                raise EventNormalizationError(
                    f"Event validation failed: {exc.errors()}"
                ) from exc

        return normalize_simulator_event(raw_event)

    def ingest_activity_batch(
        self,
        raw_events: list[dict[str, Any]],
    ) -> BatchIngestResponse:
        """Validate/normalize and ingest a batch of events with full observability."""
        started = time.perf_counter()
        batch_id = str(uuid.uuid4())
        total_received = len(raw_events)

        if total_received == 0:
            elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
            return BatchIngestResponse(
                batch_id=batch_id,
                status="empty",
                total_received=0,
                accepted=0,
                duplicates=0,
                rejected=0,
                failed=0,
                processing_time_ms=elapsed_ms,
                storage_mode=self._repository.storage_mode,
            )

        normalized_batch: list[DeveloperActivityEvent] = []
        duplicate_ids: list[str] = []
        failures: list[BatchItemFailure] = []
        seen_in_batch: set[str] = set()
        failed_count = 0

        for idx, raw_event in enumerate(raw_events):
            raw_event_id = (
                str(raw_event.get("event_id"))
                if isinstance(raw_event, dict) and raw_event.get("event_id") is not None
                else None
            )
            try:
                normalized_event = self._parse_or_normalize_event(raw_event)
            except EventNormalizationError as exc:
                failures.append(
                    BatchItemFailure(
                        index=idx,
                        event_id=raw_event_id,
                        category="rejected",
                        reason=str(exc),
                    )
                )
                continue

            try:
                already_exists = (
                    normalized_event.event_id in seen_in_batch
                    or self._repository.exists(normalized_event.event_id)
                )
            except (DatabaseConnectionError, Exception):
                failed_count += 1
                failures.append(
                    BatchItemFailure(
                        index=idx,
                        event_id=normalized_event.event_id,
                        category="failed",
                        reason="Repository error while checking event existence.",
                    )
                )
                continue

            if already_exists:
                duplicate_ids.append(normalized_event.event_id)
                continue

            seen_in_batch.add(normalized_event.event_id)
            normalized_batch.append(normalized_event)

        accepted_ids: list[str] = []
        if normalized_batch:
            try:
                inserted = self._repository.insert_batch(normalized_batch)
                accepted_ids = [event.event_id for event in inserted]
            except (DatabaseConnectionError, Exception):
                failed_count += len(normalized_batch)
                for ev in normalized_batch:
                    failures.append(
                        BatchItemFailure(
                            index=-1 if total_received == 0 else 0,
                            event_id=ev.event_id,
                            category="failed",
                            reason="Persistence backend failed to store event.",
                        )
                    )

        rejected_count = sum(1 for f in failures if f.category == "rejected")
        accepted_count = len(accepted_ids)
        duplicate_count = len(duplicate_ids)

        if failed_count > 0 and accepted_count == 0:
            batch_status = "failed"
        elif rejected_count == total_received and accepted_count == 0:
            batch_status = "failed"
        elif rejected_count > 0 or failed_count > 0:
            batch_status = "partial_success"
        else:
            batch_status = "completed"

        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
        return BatchIngestResponse(
            batch_id=batch_id,
            status=batch_status,
            total_received=total_received,
            accepted=accepted_count,
            duplicates=duplicate_count,
            rejected=rejected_count,
            failed=failed_count,
            processing_time_ms=elapsed_ms,
            storage_mode=self._repository.storage_mode,
            accepted_event_ids=accepted_ids,
            duplicate_event_ids=duplicate_ids,
            failures=failures,
        )

    def ingest_simulator_batch(
        self,
        raw_events: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Normalize and ingest a batch of simulator events, returning legacy summary keys."""
        batch_result = self.ingest_activity_batch(raw_events)
        return {
            "batch_id": batch_result.batch_id,
            "status": batch_result.status,
            "total": batch_result.total_received,
            "ingested_count": batch_result.accepted,
            "duplicate_count": batch_result.duplicates,
            "failed_count": batch_result.rejected + batch_result.failed,
            "processing_time_ms": batch_result.processing_time_ms,
            "ingested_event_ids": batch_result.accepted_event_ids,
            "duplicate_event_ids": batch_result.duplicate_event_ids,
            "errors": [
                {"index": f.index, "event_id": f.event_id, "error": f.reason}
                for f in batch_result.failures
            ],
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
