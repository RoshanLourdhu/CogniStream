"""Event normalization adapter for converting simulator events into CogniStream API events."""

from typing import Any

from pydantic import ValidationError

from app.core.event_classification import classify_event_type
from app.models.activity import ActivitySource, DeveloperActivityEvent

SOURCE_ALIAS_MAP: dict[str, str] = {
    "github": ActivitySource.GITHUB.value,
    "slack": ActivitySource.SLACK.value,
    "jira": ActivitySource.JIRA.value,
    "vscode": ActivitySource.VSCODE.value,
    "vscode_activitywatch": ActivitySource.VSCODE.value,
}

SOURCE_APPLICATION_MAP: dict[str, str] = {
    ActivitySource.GITHUB.value: "GitHub",
    ActivitySource.SLACK.value: "Slack",
    ActivitySource.JIRA.value: "Jira",
    ActivitySource.VSCODE.value: "VS Code",
}


class EventNormalizationError(ValueError):
    """Raised when an incoming simulator event cannot be normalized safely."""


def normalize_source(raw_source: Any) -> str:
    """Normalize simulator source names (e.g. 'vscode_activitywatch' -> 'vscode')."""
    if not isinstance(raw_source, str) or not raw_source.strip():
        raise EventNormalizationError("source must be a non-empty string.")
    key = raw_source.strip().lower()
    if key not in SOURCE_ALIAS_MAP:
        supported = ", ".join(sorted(SOURCE_ALIAS_MAP))
        raise EventNormalizationError(
            f"Unsupported simulator source '{raw_source}'. Supported values: {supported}."
        )
    return SOURCE_ALIAS_MAP[key]


def derive_application(normalized_source: str) -> str:
    """Derive a consistent application display name from a normalized source."""
    return SOURCE_APPLICATION_MAP.get(normalized_source, normalized_source)


def normalize_simulator_event(raw_event: Any) -> DeveloperActivityEvent:
    """Convert Sam's simulator ActivityEvent dictionary into a validated DeveloperActivityEvent.

    Mapping decisions:
    - `vscode_activitywatch` is normalized to `vscode` (with `raw_source` preserved).
    - `application` is derived consistently from the normalized `source`.
    - `metadata` is mapped into `activity_details`.
    - `developer_name`, `duration_sec`, `category`, `is_interruption`, and
      `context_tag` are preserved inside `activity_details`.
    """
    if not isinstance(raw_event, dict):
        raise EventNormalizationError("Simulator event payload must be a JSON object.")

    raw_source = raw_event.get("source")
    normalized_source = normalize_source(raw_source)

    raw_metadata = raw_event.get("metadata")
    if raw_metadata is None:
        activity_details: dict[str, Any] = {}
    elif isinstance(raw_metadata, dict):
        activity_details = dict(raw_metadata)
    else:
        raise EventNormalizationError("metadata must be a JSON object when provided.")

    if isinstance(raw_source, str) and raw_source.strip().lower() != normalized_source:
        activity_details.setdefault("raw_source", raw_source.strip().lower())

    developer_name = raw_event.get("developer_name")
    if developer_name is not None:
        if not isinstance(developer_name, str) or not developer_name.strip():
            raise EventNormalizationError(
                "developer_name must be a non-empty string when provided."
            )
        activity_details.setdefault("developer_name", developer_name.strip())

    if "duration_sec" in raw_event and raw_event["duration_sec"] is not None:
        duration_sec = raw_event["duration_sec"]
        if isinstance(duration_sec, bool) or not isinstance(duration_sec, int) or duration_sec < 0:
            raise EventNormalizationError(
                "duration_sec must be a non-negative integer."
            )
        activity_details.setdefault("duration_sec", duration_sec)

    for optional_text_field in ("category", "context_tag"):
        if optional_text_field in raw_event and raw_event[optional_text_field] is not None:
            field_val = raw_event[optional_text_field]
            if not isinstance(field_val, str) or not field_val.strip():
                raise EventNormalizationError(
                    f"{optional_text_field} must be a non-empty string when provided."
                )
            activity_details.setdefault(optional_text_field, field_val.strip())

    if "is_interruption" in raw_event and raw_event["is_interruption"] is not None:
        is_interruption = raw_event["is_interruption"]
        if not isinstance(is_interruption, bool):
            raise EventNormalizationError("is_interruption must be a boolean.")
        activity_details.setdefault("is_interruption", is_interruption)

    raw_event_type = raw_event.get("event_type")
    canonical_type = classify_event_type(
        raw_event_type if isinstance(raw_event_type, str) else None
    )
    activity_details.setdefault("canonical_event_type", canonical_type.value)
    if isinstance(raw_event_type, str) and raw_event_type.strip():
        activity_details.setdefault("original_event_type", raw_event_type.strip())

    candidate_payload = {
        "event_id": raw_event.get("event_id"),
        "developer_id": raw_event.get("developer_id"),
        "source": normalized_source,
        "event_type": raw_event_type,
        "timestamp": raw_event.get("timestamp"),
        "application": derive_application(normalized_source),
        "activity_details": activity_details,
    }

    try:
        return DeveloperActivityEvent(**candidate_payload)
    except ValidationError as exc:
        raise EventNormalizationError(
            f"Normalized event failed validation: {exc.errors()}"
        ) from exc
