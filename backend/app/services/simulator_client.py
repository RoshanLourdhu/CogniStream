"""HTTP client adapter for retrieving simulated developer activity events."""

import logging
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


class SimulatorClientError(Exception):
    """Raised when the activity simulator API cannot be reached or returns invalid data."""


class SimulatorClient:
    """Reusable HTTP client for Sam's CogniStream Activity Simulator API."""

    def __init__(
        self,
        base_url: str | None = None,
        timeout: float | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        resolved_base = (base_url or settings.simulator_base_url).rstrip("/")
        self.base_url = resolved_base
        self.timeout = timeout if timeout is not None else settings.simulator_timeout_seconds
        self._transport = transport

    def _build_client(self) -> httpx.Client:
        return httpx.Client(
            base_url=self.base_url,
            timeout=self.timeout,
            transport=self._transport,
        )

    def _request_events(self, path: str, params: dict[str, Any]) -> list[dict[str, Any]]:
        """Execute a GET request against the simulator and validate its JSON envelope."""
        try:
            with self._build_client() as client:
                response = client.get(path, params=params)
                response.raise_for_status()
        except httpx.TimeoutException as exc:
            logger.warning("Simulator request timed out (%s%s): %s", self.base_url, path, exc)
            raise SimulatorClientError("Activity simulator request timed out.") from exc
        except httpx.HTTPStatusError as exc:
            status_code = exc.response.status_code
            logger.warning(
                "Simulator returned HTTP %s for %s%s", status_code, self.base_url, path
            )
            raise SimulatorClientError(
                f"Activity simulator returned HTTP {status_code}."
            ) from exc
        except httpx.RequestError as exc:
            logger.warning("Simulator connection error (%s%s): %s", self.base_url, path, exc)
            raise SimulatorClientError(
                "Unable to connect to the activity simulator service."
            ) from exc

        try:
            payload = response.json()
        except ValueError as exc:
            logger.warning("Simulator returned non-JSON response for %s", path)
            raise SimulatorClientError(
                "Activity simulator returned invalid JSON."
            ) from exc

        if not isinstance(payload, dict) or not isinstance(payload.get("events"), list):
            logger.warning("Simulator response missing 'events' list for %s", path)
            raise SimulatorClientError(
                "Activity simulator response must be a JSON object containing an 'events' list."
            )

        events = payload["events"]
        if not all(isinstance(item, dict) for item in events):
            raise SimulatorClientError(
                "Activity simulator 'events' list must contain JSON objects."
            )

        logger.info("Retrieved %d simulated events from %s%s", len(events), self.base_url, path)
        return events

    def fetch_events(
        self,
        days: int = 1,
        seed: int = 42,
        source: str | None = None,
    ) -> list[dict[str, Any]]:
        """Retrieve simulated events from GET /events."""
        params: dict[str, Any] = {"days": days, "seed": seed}
        if source is not None:
            params["source"] = source
        return self._request_events("/events", params=params)

    def fetch_events_by_source(
        self,
        source_name: str,
        days: int = 1,
        seed: int = 42,
    ) -> list[dict[str, Any]]:
        """Retrieve simulated events for a specific source from GET /events/{source_name}."""
        if not source_name or not source_name.strip():
            raise SimulatorClientError("source_name must be a non-empty string.")
        return self._request_events(
            f"/events/{source_name.strip()}",
            params={"days": days, "seed": seed},
        )
