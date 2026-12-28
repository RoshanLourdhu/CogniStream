"""Pydantic schemas for developer activity event ingestion and retrieval."""

from datetime import datetime
from enum import Enum
import json
from typing import Any

from pydantic import BaseModel, Field, ValidationInfo, field_validator


class ActivitySource(str, Enum):
    """Supported developer activity event sources."""

    GITHUB = "github"
    SLACK = "slack"
    JIRA = "jira"
    VSCODE = "vscode"


SUPPORTED_SOURCES_TEXT = ", ".join(source.value for source in ActivitySource)


class DeveloperActivityEvent(BaseModel):
    """Validated developer activity event payload."""

    event_id: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Unique identifier for the developer activity event.",
    )
    developer_id: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Unique identifier of the developer.",
    )
    source: ActivitySource = Field(
        ...,
        description="Originating platform or tool (github, slack, jira, vscode).",
    )
    event_type: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Category or action type of the activity event.",
    )
    timestamp: datetime = Field(
        ...,
        description="ISO-8601 timestamp indicating when the activity occurred.",
    )
    application: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Application or client name where the activity occurred.",
    )
    activity_details: dict[str, Any] = Field(
        default_factory=dict,
        description="Structured, extensible JSON-compatible payload for source-specific metadata.",
    )

    @field_validator("event_id", "developer_id", "event_type", "application")
    @classmethod
    def validate_non_blank_strings(cls, value: str, info: ValidationInfo) -> str:
        """Reject empty or whitespace-only strings and trim surrounding whitespace."""
        stripped = value.strip()
        if not stripped:
            raise ValueError(
                f"{info.field_name} must not be empty or whitespace-only."
            )
        return stripped

    @field_validator("source", mode="before")
    @classmethod
    def validate_source(cls, value: Any) -> Any:
        """Normalize and validate activity source against supported platforms."""
        if isinstance(value, str):
            normalized = value.strip().lower()
            valid_values = {member.value for member in ActivitySource}
            if normalized not in valid_values:
                raise ValueError(
                    f"Unsupported activity source '{value}'. "
                    f"Supported sources are: {SUPPORTED_SOURCES_TEXT}."
                )
            return normalized
        return value

    @field_validator("timestamp", mode="before")
    @classmethod
    def validate_iso_timestamp(cls, value: Any) -> Any:
        """Ensure timestamps are valid ISO-8601 strings or datetime objects."""
        if isinstance(value, (int, float, bool)) or value is None:
            raise ValueError(
                "timestamp must be a valid ISO-8601 datetime string "
                "(e.g. '2026-12-15T10:00:00Z')."
            )
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                raise ValueError("timestamp must not be empty or whitespace-only.")
            return stripped
        return value

    @field_validator("activity_details", mode="before")
    @classmethod
    def validate_activity_details(cls, value: Any) -> dict[str, Any]:
        """Ensure activity_details is a JSON-compatible key-value object."""
        if not isinstance(value, dict):
            raise ValueError(
                "activity_details must be a JSON object (key-value mapping)."
            )
        for key in value:
            if not isinstance(key, str) or not key.strip():
                raise ValueError(
                    "activity_details keys must be non-empty strings."
                )
        try:
            json.dumps(value, allow_nan=False)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                "activity_details must contain only JSON-compatible values."
            ) from exc
        return value


class ActivityIngestResponse(BaseModel):
    """Structured response returned after ingesting an activity event."""

    status: str = Field(default="accepted")
    message: str
    event_id: str
    received_at: datetime
    storage_mode: str = Field(default="in-memory (session-only)")
    event: DeveloperActivityEvent


class ActivityListResponse(BaseModel):
    """Structured response returned when listing session activity events."""

    count: int
    storage_mode: str = Field(default="in-memory (session-only)")
    note: str
    activities: list[DeveloperActivityEvent]


class ErrorDetail(BaseModel):
    """Structured error body returned on failed API requests."""

    code: str
    message: str
    details: Any = None


class ErrorResponse(BaseModel):
    """Top-level error response envelope."""

    error: ErrorDetail


class BatchActivityRequest(BaseModel):
    """Request payload for ingesting a batch of developer activity events."""

    events: list[dict[str, Any]] = Field(
        ...,
        description="List of activity events (API or simulator format) to ingest.",
    )


class BatchItemFailure(BaseModel):
    """Per-item failure detail recorded during batch ingestion."""

    index: int = Field(..., ge=0, description="Zero-based index in the submitted batch.")
    event_id: str | None = Field(
        default=None,
        description="Event identifier when extractable from the raw payload.",
    )
    category: str = Field(
        ...,
        description="Failure category ('rejected' for validation errors, 'failed' for persistence errors).",
    )
    reason: str = Field(..., description="Safe human-readable error summary.")


class BatchIngestResponse(BaseModel):
    """Structured observability summary returned for batch ingestion."""

    batch_id: str = Field(..., description="Unique identifier for this batch execution.")
    status: str = Field(
        ...,
        description="Overall batch status: completed, empty, partial_success, or failed.",
    )
    total_received: int = Field(..., ge=0, description="Total events in the batch.")
    accepted: int = Field(..., ge=0, description="Newly persisted events.")
    duplicates: int = Field(..., ge=0, description="Skipped duplicate events.")
    rejected: int = Field(..., ge=0, description="Events rejected during validation/normalization.")
    failed: int = Field(..., ge=0, description="Valid events that failed persistence.")
    processing_time_ms: float = Field(
        ...,
        ge=0.0,
        description="Elapsed batch processing duration in milliseconds.",
    )
    storage_mode: str = Field(..., description="Active repository storage mode.")
    accepted_event_ids: list[str] = Field(
        default_factory=list,
        description="Event IDs persisted in this batch.",
    )
    duplicate_event_ids: list[str] = Field(
        default_factory=list,
        description="Event IDs skipped as duplicates.",
    )
    failures: list[BatchItemFailure] = Field(
        default_factory=list,
        description="Per-item rejection or persistence failure details.",
    )
