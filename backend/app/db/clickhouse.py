"""ClickHouse connection lifecycle management for CogniStream.

When CLICKHOUSE_ENABLED is false (the default), no network connection or
driver import is attempted during application startup or testing.
"""

import importlib
import logging
from typing import Any

from app.core.config import Settings, settings

logger = logging.getLogger(__name__)


class DatabaseConnectionError(RuntimeError):
    """Raised when ClickHouse is enabled but a connection cannot be established."""


class ClickHouseConnectionManager:
    """Manages lazy, safe ClickHouse client initialization and teardown."""

    def __init__(self, app_settings: Settings = settings) -> None:
        self._settings = app_settings
        self._client: Any = None

    @property
    def enabled(self) -> bool:
        """Return whether ClickHouse persistence is enabled."""
        return self._settings.clickhouse_enabled

    @property
    def is_connected(self) -> bool:
        """Return whether an active ClickHouse client is open."""
        return self._client is not None

    @property
    def qualified_table(self) -> str:
        """Return the qualified ClickHouse table name (e.g. cognistream.activity_events)."""
        return f"{self._settings.clickhouse_database}.{self._settings.clickhouse_table}"

    def connect(self) -> Any:
        """Initialize the ClickHouse client when enabled; no-op when disabled."""
        if not self.enabled:
            logger.debug("ClickHouse persistence is disabled; skipping connection.")
            return None

        if self._client is not None:
            return self._client

        try:
            clickhouse_connect = importlib.import_module("clickhouse_connect")
        except ImportError as exc:
            raise DatabaseConnectionError(
                "CLICKHOUSE_ENABLED is true, but 'clickhouse-connect' is not installed."
            ) from exc

        try:
            self._client = clickhouse_connect.get_client(
                host=self._settings.clickhouse_host,
                port=self._settings.clickhouse_port,
                username=self._settings.clickhouse_user,
                password=self._settings.clickhouse_password,
                database=self._settings.clickhouse_database,
            )
            ping_fn = getattr(self._client, "ping", None)
            if callable(ping_fn):
                ping_fn()
            logger.info(
                "Connected to ClickHouse at %s:%s/%s",
                self._settings.clickhouse_host,
                self._settings.clickhouse_port,
                self._settings.clickhouse_database,
            )
            return self._client
        except Exception as exc:
            self._client = None
            raise DatabaseConnectionError(
                f"Failed to connect to ClickHouse at "
                f"{self._settings.clickhouse_host}:{self._settings.clickhouse_port}: {exc}"
            ) from exc

    def ping(self) -> bool:
        """Verify ClickHouse connectivity using the managed client without writing data."""
        if not self.enabled:
            return False

        client = self._client if self._client is not None else self.connect()
        if client is None:
            raise DatabaseConnectionError("ClickHouse client is not initialized.")

        try:
            ping_fn = getattr(client, "ping", None)
            if callable(ping_fn):
                result = ping_fn()
                if result is False:
                    raise DatabaseConnectionError("ClickHouse ping returned false.")
                return True

            command_fn = getattr(client, "command", None)
            if callable(command_fn):
                command_fn("SELECT 1")
            return True
        except DatabaseConnectionError:
            raise
        except Exception as exc:
            raise DatabaseConnectionError("ClickHouse readiness ping failed.") from exc

    def close(self) -> None:
        """Close the ClickHouse client if one is open."""
        if self._client is not None:
            try:
                close_fn = getattr(self._client, "close", None)
                if callable(close_fn):
                    close_fn()
            finally:
                self._client = None
                logger.info("Closed ClickHouse connection.")

    def health_status(self) -> dict[str, Any]:
        """Return safe non-secret database readiness metadata."""
        return {
            "enabled": self.enabled,
            "connected": self.is_connected,
            "host": self._settings.clickhouse_host,
            "port": self._settings.clickhouse_port,
            "database": self._settings.clickhouse_database,
            "table": self._settings.clickhouse_table,
        }


clickhouse_manager = ClickHouseConnectionManager()
