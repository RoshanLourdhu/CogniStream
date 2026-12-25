"""Persistence abstraction and repository adapters for developer activity events."""

from abc import ABC, abstractmethod
from datetime import datetime, timezone
import json
from typing import Any
import uuid

from app.core.config import Settings, settings
from app.core.exceptions import DuplicateActivityError
from app.db.clickhouse import ClickHouseConnectionManager, DatabaseConnectionError
from app.models.activity import ActivitySource, DeveloperActivityEvent
from app.services.event_normalizer import derive_application, normalize_source

CLICKHOUSE_COLUMNS = (
    "event_id",
    "developer_id",
    "developer_name",
    "timestamp",
    "duration_sec",
    "source",
    "event_type",
    "category",
    "is_interruption",
    "context_tag",
    "metadata",
)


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
        start_date: datetime | None = None,
        end_date: datetime | None = None,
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
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        limit: int | None = None,
    ) -> list[DeveloperActivityEvent]:
        results = self._activities
        if developer_id is not None:
            results = [item for item in results if item.developer_id == developer_id]
        if source is not None:
            results = [item for item in results if item.source == source]
        if start_date is not None:
            start_utc = (
                start_date.astimezone(timezone.utc)
                if start_date.tzinfo is not None
                else start_date.replace(tzinfo=timezone.utc)
            )
            results = [
                item
                for item in results
                if (
                    item.timestamp.astimezone(timezone.utc)
                    if item.timestamp.tzinfo is not None
                    else item.timestamp.replace(tzinfo=timezone.utc)
                )
                >= start_utc
            ]
        if end_date is not None:
            end_utc = (
                end_date.astimezone(timezone.utc)
                if end_date.tzinfo is not None
                else end_date.replace(tzinfo=timezone.utc)
            )
            results = [
                item
                for item in results
                if (
                    item.timestamp.astimezone(timezone.utc)
                    if item.timestamp.tzinfo is not None
                    else item.timestamp.replace(tzinfo=timezone.utc)
                )
                <= end_utc
            ]
        if limit is not None:
            results = results[:limit]
        return list(results)

    def clear(self) -> None:
        self._activities.clear()
        self._seen_event_ids.clear()


class ClickHouseActivityRepository(ActivityRepository):
    """ClickHouse repository adapter aligned with Nisha's cognistream.activity_events schema.

    Schema compatibility notes:
    - `cognistream.activity_events` uses `event_id UUID`; non-UUID event IDs are
      deterministically mapped via UUIDv5 with the original ID preserved in
      `metadata.raw_event_id`.
    - `application` is preserved inside `metadata.application` since the SQL
      table does not define a separate `application` column.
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
    def normalize_uuid(event_id: str) -> str:
        """Return a canonical UUID string for ClickHouse's UUID column."""
        try:
            return str(uuid.UUID(event_id))
        except ValueError:
            return str(uuid.uuid5(uuid.NAMESPACE_OID, event_id))

    @classmethod
    def to_clickhouse_row(cls, event: DeveloperActivityEvent) -> dict[str, Any]:
        """Map a DeveloperActivityEvent into a row matching cognistream.activity_events."""
        details = dict(event.activity_details)
        ch_uuid = cls.normalize_uuid(event.event_id)
        if ch_uuid != event.event_id:
            details.setdefault("raw_event_id", event.event_id)
        details.setdefault("application", event.application)

        ts_utc = (
            event.timestamp.astimezone(timezone.utc)
            if event.timestamp.tzinfo is not None
            else event.timestamp.replace(tzinfo=timezone.utc)
        )
        raw_duration = details.get("duration_sec", 0)
        duration_sec = (
            raw_duration
            if isinstance(raw_duration, int) and not isinstance(raw_duration, bool) and raw_duration >= 0
            else 0
        )

        return {
            "event_id": ch_uuid,
            "developer_id": event.developer_id,
            "developer_name": str(details.get("developer_name", "")),
            "timestamp": ts_utc,
            "duration_sec": duration_sec,
            "source": event.source.value,
            "event_type": event.event_type,
            "category": str(details.get("category", "")),
            "is_interruption": bool(details.get("is_interruption", False)),
            "context_tag": str(details.get("context_tag", "")),
            "metadata": json.dumps(details),
        }

    @staticmethod
    def from_clickhouse_row(row: tuple[Any, ...] | dict[str, Any]) -> DeveloperActivityEvent:
        """Deserialize a cognistream.activity_events row into DeveloperActivityEvent."""
        if isinstance(row, dict):
            data = row
        else:
            data = dict(zip(CLICKHOUSE_COLUMNS, row))

        raw_metadata = data.get("metadata") or "{}"
        try:
            details = json.loads(raw_metadata) if isinstance(raw_metadata, str) else dict(raw_metadata)
        except (TypeError, ValueError):
            details = {}

        if not isinstance(details, dict):
            details = {}

        if data.get("developer_name"):
            details.setdefault("developer_name", str(data["developer_name"]))
        if data.get("duration_sec") is not None:
            details.setdefault("duration_sec", int(data["duration_sec"]))
        if data.get("category"):
            details.setdefault("category", str(data["category"]))
        if data.get("is_interruption") is not None:
            details.setdefault("is_interruption", bool(data["is_interruption"]))
        if data.get("context_tag"):
            details.setdefault("context_tag", str(data["context_tag"]))

        raw_source_val = str(data["source"])
        normalized_source_str = normalize_source(raw_source_val)
        if raw_source_val.strip().lower() != normalized_source_str:
            details.setdefault("raw_source", raw_source_val.strip().lower())
        event_id = str(details.get("raw_event_id") or data["event_id"])
        application = str(
            details.get("application") or derive_application(normalized_source_str)
        )

        return DeveloperActivityEvent(
            event_id=event_id,
            developer_id=str(data["developer_id"]),
            source=ActivitySource(normalized_source_str),
            event_type=str(data["event_type"]),
            timestamp=data["timestamp"],
            application=application,
            activity_details=details,
        )

    def _require_client(self) -> Any:
        client = self._manager.connect()
        if client is None:
            raise DatabaseConnectionError(
                "ClickHouse repository cannot execute queries while CLICKHOUSE_ENABLED is false."
            )
        return client

    def exists(self, event_id: str) -> bool:
        client = self._require_client()
        ch_uuid = self.normalize_uuid(event_id)
        try:
            result = client.query(
                f"SELECT count() FROM {self._manager.qualified_table} WHERE event_id = %(event_id)s",
                parameters={"event_id": ch_uuid},
            )
        except Exception as exc:
            raise DatabaseConnectionError(f"ClickHouse existence check failed: {exc}") from exc
        rows = getattr(result, "result_rows", [])
        return bool(rows and rows[0][0] > 0)

    def insert_event(self, event: DeveloperActivityEvent) -> DeveloperActivityEvent:
        if self.exists(event.event_id):
            raise DuplicateActivityError(event.event_id)
        self.insert_batch([event])
        return event

    def insert_batch(
        self,
        events: list[DeveloperActivityEvent],
    ) -> list[DeveloperActivityEvent]:
        if not events:
            return []

        client = self._require_client()
        unique_events: list[DeveloperActivityEvent] = []
        seen_uuids: set[str] = set()
        for event in events:
            ch_uuid = self.normalize_uuid(event.event_id)
            if ch_uuid not in seen_uuids:
                seen_uuids.add(ch_uuid)
                unique_events.append(event)

        try:
            existing_result = client.query(
                f"SELECT toString(event_id) FROM {self._manager.qualified_table} "
                "WHERE event_id IN %(event_ids)s",
                parameters={"event_ids": list(seen_uuids)},
            )
            existing_uuids = {
                str(row[0]) for row in getattr(existing_result, "result_rows", [])
            }
        except Exception as exc:
            raise DatabaseConnectionError(
                f"ClickHouse batch duplicate check failed: {exc}"
            ) from exc

        to_insert = [
            event
            for event in unique_events
            if self.normalize_uuid(event.event_id) not in existing_uuids
        ]
        if not to_insert:
            return []

        rows = [self.to_clickhouse_row(event) for event in to_insert]
        data = [[row[col] for col in CLICKHOUSE_COLUMNS] for row in rows]
        try:
            client.insert(
                self._manager.qualified_table,
                data,
                column_names=list(CLICKHOUSE_COLUMNS),
            )
        except Exception as exc:
            raise DatabaseConnectionError(f"ClickHouse batch insert failed: {exc}") from exc

        return to_insert

    def list_events(
        self,
        *,
        developer_id: str | None = None,
        source: ActivitySource | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        limit: int | None = None,
    ) -> list[DeveloperActivityEvent]:
        client = self._require_client()
        conditions: list[str] = []
        parameters: dict[str, Any] = {}

        if developer_id is not None:
            conditions.append("developer_id = %(developer_id)s")
            parameters["developer_id"] = developer_id
        if source is not None:
            conditions.append("source = %(source)s")
            parameters["source"] = source.value
        if start_date is not None:
            conditions.append("timestamp >= %(start_date)s")
            parameters["start_date"] = (
                start_date.astimezone(timezone.utc)
                if start_date.tzinfo is not None
                else start_date.replace(tzinfo=timezone.utc)
            )
        if end_date is not None:
            conditions.append("timestamp <= %(end_date)s")
            parameters["end_date"] = (
                end_date.astimezone(timezone.utc)
                if end_date.tzinfo is not None
                else end_date.replace(tzinfo=timezone.utc)
            )

        where_clause = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        limit_clause = ""
        if limit is not None:
            limit_clause = " LIMIT %(limit)s"
            parameters["limit"] = int(limit)

        columns_sql = ", ".join(CLICKHOUSE_COLUMNS)
        query = (
            f"SELECT {columns_sql} FROM {self._manager.qualified_table}"
            f"{where_clause} ORDER BY timestamp DESC{limit_clause}"
        )

        try:
            result = client.query(query, parameters=parameters)
        except Exception as exc:
            raise DatabaseConnectionError(f"ClickHouse query failed: {exc}") from exc

        rows = getattr(result, "result_rows", [])
        return [self.from_clickhouse_row(row) for row in rows]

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
