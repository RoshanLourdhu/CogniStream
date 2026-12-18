"""Persistence abstraction and repository adapters for developer activity events."""

from abc import ABC, abstractmethod
import json
from typing import Any

from app.core.config import Settings, settings
from app.core.exceptions import DuplicateActivityError
from app.db.clickhouse import ClickHouseConnectionManager, DatabaseConnectionError
from app.models.activity import ActivitySource, DeveloperActivityEvent


class ActivityRepository(ABC):
    """Abstract persistence interface for developer activity events."""

    @property
    @abstractmethod
    def storage_mode(self) -> str:
        """Human-readable identifier for the active storage backend."""

    @property
    @abstractmethod
    def storage_note(self) -> str:
        """Operational note describing persistence guarantees of this adapter."""

    @abstractmethod
    def insert_event(self, event: DeveloperActivityEvent) -> DeveloperActivityEvent:
        """Persist a single validated activity event."""

    @abstractmethod
    def insert_batch(
        self,
        events: list[DeveloperActivityEvent],
    ) -> list[DeveloperActivityEvent]:
        """Persist a batch of validated activity events."""

    @abstractmethod
    def list_events(
        self,
        *,
        developer_id: str | None = None,
        source: ActivitySource | None = None,
        limit: int | None = None,
    ) -> list[DeveloperActivityEvent]:
        """Retrieve stored activity events with optional filtering."""

    @abstractmethod
    def exists(self, event_id: str) -> bool:
        """Return True if an event with the given event_id already exists."""

    @abstractmethod
    def clear(self) -> None:
        """Clear stored events (primarily for in-memory session resets and tests)."""


class InMemoryActivityRepository(ActivityRepository):
    """Temporary in-memory session repository adapter."""

    def __init__(self) -> None:
        self._activities: list[DeveloperActivityEvent] = []
        self._seen_event_ids: set[str] = set()

    @property
    def storage_mode(self) -> str:
        return "in-memory (session-only)"

    @property
    def storage_note(self) -> str:
        return (
            "Events are stored in memory for the current application session only "
            "and are not persisted across restarts."
        )

    def exists(self, event_id: str) -> bool:
        return event_id in self._seen_event_ids

    def insert_event(self, event: DeveloperActivityEvent) -> DeveloperActivityEvent:
        if self.exists(event.event_id):
            raise DuplicateActivityError(event.event_id)
        self._seen_event_ids.add(event.event_id)
        self._activities.append(event)
        return event

    def insert_batch(
        self,
        events: list[DeveloperActivityEvent],
    ) -> list[DeveloperActivityEvent]:
        inserted: list[DeveloperActivityEvent] = []
        for event in events:
            if not self.exists(event.event_id):
                self._seen_event_ids.add(event.event_id)
                self._activities.append(event)
                inserted.append(event)
        return inserted

    def list_events(
        self,
        *,
        developer_id: str | None = None,
        source: ActivitySource | None = None,
        limit: int | None = None,
    ) -> list[DeveloperActivityEvent]:
        results = self._activities
        if developer_id is not None:
            results = [item for item in results if item.developer_id == developer_id]
        if source is not None:
            results = [item for item in results if item.source == source]
        if limit is not None:
            results = results[:limit]
        return list(results)

    def clear(self) -> None:
        self._activities.clear()
        self._seen_event_ids.clear()


class ClickHouseActivityRepository(ActivityRepository):
    """ClickHouse repository adapter aligned with cognistream.activity_events.

    Prepared for Nisha's ClickHouse schema:
      cognistream.activity_events (
        event_id, developer_id, developer_name, timestamp, duration_sec,
        source, event_type, category, is_interruption, context_tag, metadata
      )
    """

    def __init__(self, connection_manager: ClickHouseConnectionManager) -> None:
        self._manager = connection_manager

    @property
    def storage_mode(self) -> str:
        return "clickhouse"

    @property
    def storage_note(self) -> str:
        return f"Events are persisted in ClickHouse table {self._manager.qualified_table}."

    @staticmethod
    def to_clickhouse_row(event: DeveloperActivityEvent) -> dict[str, Any]:
        """Map a DeveloperActivityEvent into a row matching cognistream.activity_events."""
        details = dict(event.activity_details)
        return {
            "event_id": event.event_id,
            "developer_id": event.developer_id,
            "developer_name": str(details.get("developer_name", "")),
            "timestamp": event.timestamp,
            "duration_sec": int(details.get("duration_sec", 0)),
            "source": event.source.value,
            "event_type": event.event_type,
            "category": str(details.get("category", "")),
            "is_interruption": bool(details.get("is_interruption", False)),
            "context_tag": str(details.get("context_tag", "")),
            "metadata": json.dumps(details),
        }

    def _require_client(self) -> Any:
        client = self._manager.connect()
        if client is None:
            raise DatabaseConnectionError(
                "ClickHouse repository cannot execute queries while CLICKHOUSE_ENABLED is false."
            )
        return client

    def exists(self, event_id: str) -> bool:
        client = self._require_client()
        result = client.query(
            f"SELECT count() FROM {self._manager.qualified_table} WHERE event_id = %(event_id)s",
            parameters={"event_id": event_id},
        )
        rows = getattr(result, "result_rows", [])
        return bool(rows and rows[0][0] > 0)

    def insert_event(self, event: DeveloperActivityEvent) -> DeveloperActivityEvent:
        if self.exists(event.event_id):
            raise DuplicateActivityError(event.event_id)
        return self.insert_batch([event])[0]

    def insert_batch(
        self,
        events: list[DeveloperActivityEvent],
    ) -> list[DeveloperActivityEvent]:
        if not events:
            return []
        client = self._require_client()
        rows = [self.to_clickhouse_row(event) for event in events]
        columns = list(rows[0].keys())
        data = [[row[col] for col in columns] for row in rows]
        client.insert(self._manager.qualified_table, data, column_names=columns)
        return list(events)

    def list_events(
        self,
        *,
        developer_id: str | None = None,
        source: ActivitySource | None = None,
        limit: int | None = None,
    ) -> list[DeveloperActivityEvent]:
        raise NotImplementedError(
            "ClickHouse query deserialization will be finalized with Nisha's analytics module."
        )

    def clear(self) -> None:
        raise NotImplementedError(
            "Clearing persistent ClickHouse tables is not supported via ActivityRepository."
        )


def create_activity_repository(
    app_settings: Settings = settings,
    connection_manager: ClickHouseConnectionManager | None = None,
) -> ActivityRepository:
    """Select the configured ActivityRepository implementation."""
    if app_settings.clickhouse_enabled:
        manager = connection_manager or ClickHouseConnectionManager(app_settings)
        return ClickHouseActivityRepository(manager)
    return InMemoryActivityRepository()
