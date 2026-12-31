from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple
import uuid

VALID_SOURCES = {"vscode_activitywatch", "github", "slack", "jira"}
VALID_CATEGORIES = {"deep_work", "code_review", "communication", "task_management", "idle"}

REQUIRED_KEYS = {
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
}
NON_EMPTY_STR_KEYS: Tuple[str, ...] = (
    "event_id",
    "developer_id",
    "developer_name",
    "event_type",
    "context_tag",
)
JIRA_EVENT_TYPES = {"issue_status_update", "issue_blocker_flagged"}
VALID_CONTEXT_SWITCH_TYPES = {"planned", "unplanned"}

# Known simulator event_type -> (expected source, expected category)
KNOWN_EVENT_RULES: Dict[str, Tuple[str, str]] = {
    "active_coding": ("vscode_activitywatch", "deep_work"),
    "idle_period": ("vscode_activitywatch", "idle"),
    "git_commit": ("github", "deep_work"),
    "pr_review": ("github", "code_review"),
    "pr_opened": ("github", "code_review"),
    "pr_merged": ("github", "code_review"),
    "slack_message_thread": ("slack", "communication"),
    "issue_status_update": ("jira", "task_management"),
    "issue_blocker_flagged": ("jira", "task_management"),
}


def parse_iso_utc(value: Any) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Expected ISO-8601 UTC timestamp ending with 'Z', got {value!r}")
    if value != value.strip() or "T" not in value or not value.endswith("Z"):
        raise ValueError(f"Expected ISO-8601 UTC timestamp ending with 'Z', got {value!r}")
    body = value[:-1]
    date_part, sep, time_part = body.partition("T")
    if not sep or not date_part or not time_part or "+" in time_part or "-" in time_part:
        raise ValueError(f"Expected ISO-8601 UTC timestamp ending with 'Z', got {value!r}")
    try:
        dt = datetime.fromisoformat(f"{body}+00:00")
    except ValueError as exc:
        raise ValueError(f"Expected ISO-8601 UTC timestamp ending with 'Z', got {value!r}") from exc
    return dt.astimezone(timezone.utc)


def _require_non_empty_str(name: str, value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string.")
    return value


@dataclass
class ActivityEvent:
    event_id: str
    developer_id: str
    developer_name: str
    timestamp: str
    duration_sec: int
    source: str
    event_type: str
    category: str
    is_interruption: bool
    context_tag: str
    metadata: Dict[str, Any]

    @staticmethod
    def create(
        developer_id: str,
        developer_name: str,
        timestamp: str,
        duration_sec: int,
        source: str,
        event_type: str,
        category: str,
        is_interruption: bool,
        context_tag: str,
        metadata: Optional[Dict[str, Any]] = None,
        event_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        resolved_event_id = (
            str(uuid.uuid4()) if event_id is None else _require_non_empty_str("event_id", event_id)
        )
        _require_non_empty_str("developer_id", developer_id)
        _require_non_empty_str("developer_name", developer_name)
        parse_iso_utc(timestamp)
        if isinstance(duration_sec, bool) or not isinstance(duration_sec, int) or duration_sec < 0:
            raise ValueError("duration_sec must be a non-negative integer.")
        if source not in VALID_SOURCES:
            raise ValueError(f"Invalid source: {source}")
        _require_non_empty_str("event_type", event_type)
        if category not in VALID_CATEGORIES:
            raise ValueError(f"Invalid category: {category}")
        if not isinstance(is_interruption, bool):
            raise ValueError("is_interruption must be a boolean.")
        _require_non_empty_str("context_tag", context_tag)
        if metadata is not None and not isinstance(metadata, dict):
            raise ValueError("metadata must be a dictionary.")

        return asdict(
            ActivityEvent(
                event_id=resolved_event_id,
                developer_id=developer_id,
                developer_name=developer_name,
                timestamp=timestamp,
                duration_sec=duration_sec,
                source=source,
                event_type=event_type,
                category=category,
                is_interruption=is_interruption,
                context_tag=context_tag,
                metadata=dict(metadata) if metadata is not None else {},
            )
        )
