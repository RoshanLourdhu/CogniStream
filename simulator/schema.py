from dataclasses import dataclass, asdict
from typing import Dict, Any, Optional
import uuid

VALID_SOURCES = {"vscode_activitywatch", "github", "slack", "jira"}
VALID_CATEGORIES = {"deep_work", "code_review", "communication", "task_management", "idle"}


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
        if source not in VALID_SOURCES:
            raise ValueError(f"Invalid source: {source}")
        if category not in VALID_CATEGORIES:
            raise ValueError(f"Invalid category: {category}")
        if duration_sec < 0:
            raise ValueError("duration_sec cannot be negative")

        return asdict(
            ActivityEvent(
                event_id=event_id or str(uuid.uuid4()),
                developer_id=developer_id,
                developer_name=developer_name,
                timestamp=timestamp,
                duration_sec=duration_sec,
                source=source,
                event_type=event_type,
                category=category,
                is_interruption=is_interruption,
                context_tag=context_tag,
                metadata=metadata or {},
            )
        )
