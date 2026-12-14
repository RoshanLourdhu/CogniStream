"""Pydantic schemas for developer activity event ingestion and retrieval."""

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator


class ActivitySource(str, Enum):
    """Supported developer activity event sources."""

    GITHUB = "github"
    SLACK = "slack"
    JIRA = "jira"
    VSCODE = "vscode"


class DeveloperActivityEvent(BaseModel):
    """Validated developer activity event payload."""

    event_id: str = Field(
        ...,
        min_length=1,
        description="Unique identifier for the developer activity event.",
    )
    developer_id: str = Field(
        ...,
        min_length=1,
        description="Unique identifier of the developer.",
    )
    source: ActivitySource = Field(
        ...,
        description="Originating platform or tool (github, slack, jira, vscode).",
    )
    event_type: str = Field(
        ...,
        min_length=1,
        description="Category or action type of the activity event.",
    )
    timestamp: datetime = Field(
        ...,
        description="ISO-8601 timestamp indicating when the activity occurred.",
    )
    application: str = Field(
        ...,
        min_length=1,
        description="Application or client name where the activity occurred.",
    )
    activity_details: dict[str, Any] = Field(
        default_factory=dict,
        description="Structured, extensible payload for source-specific metadata.",
    )

    @field_validator("event_id", "developer_id", "event_type", "application")
    @classmethod
    def validate_non_blank_strings(cls, value: str) -> str:
        """Reject whitespace-only strings and normalize surrounding whitespace."""
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field must not be empty or whitespace-only.")
        return stripped

    @field_validator("timestamp", mode="before")
    @classmethod
    def validate_iso_timestamp(cls, value: Any) -> Any:
        """Ensure timestamps are valid ISO-8601 strings or datetime objects."""
        if isinstance(value, (int, float, bool)):
            raise ValueError(
                "timestamp must be a valid ISO-8601 datetime string (e.g. '2026-12-14T10:00:00Z')."
            )
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                raise ValueError("timestamp must not be empty.")
            return stripped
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
