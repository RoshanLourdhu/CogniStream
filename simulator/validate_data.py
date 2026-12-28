import json
import argparse
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

try:
    from simulator.schema import VALID_CATEGORIES, VALID_SOURCES
except ImportError:
    from schema import VALID_CATEGORIES, VALID_SOURCES

REQUIRED_KEYS = {
    "event_id", "developer_id", "developer_name", "timestamp",
    "duration_sec", "source", "event_type", "category",
    "is_interruption", "context_tag", "metadata",
}
NON_EMPTY_STR_KEYS = (
    "event_id", "developer_id", "developer_name", "event_type", "context_tag",
)
JIRA_EVENT_TYPES = {"issue_status_update", "issue_blocker_flagged"}


def parse_iso_utc(value: Any) -> datetime:
    if not isinstance(value, str) or not value.endswith("Z"):
        raise ValueError(f"Expected ISO-8601 UTC timestamp ending with 'Z', got {value!r}")
    return datetime.fromisoformat(value[:-1] + "+00:00").astimezone(timezone.utc)


def validate_events(
    events: Any, strict_pr_balance: bool = False
) -> Tuple[List[str], Dict[str, Any]]:
    if not isinstance(events, list) or len(events) == 0:
        return ["Dataset must be a non-empty JSON list."], {}

    errors: List[str] = []
    seen_ids = set()
    developers = set()
    timestamps: List[datetime] = []
    source_counts: Counter = Counter()
    category_counts: Counter = Counter()
    interruption_counts: Counter = Counter()
    events_by_id = {
        event["event_id"]: event
        for event in events
        if isinstance(event, dict)
        and isinstance(event.get("event_id"), str)
        and event["event_id"].strip()
    }
    event_type_counts = Counter(
        event.get("event_type")
        for event in events
        if isinstance(event, dict) and isinstance(event.get("event_type"), str)
    )

    for idx, event in enumerate(events):
        if not isinstance(event, dict):
            errors.append(f"Event {idx} must be a JSON object.")
            continue

        event_type = event.get("event_type")
        metadata = event.get("metadata")
        if event_type == "idle_period":
            paired_event_id = (
                metadata.get("paired_event_id")
                if isinstance(metadata, dict)
                else None
            )
            paired_event = (
                events_by_id.get(paired_event_id)
                if isinstance(paired_event_id, str)
                else None
            )
            if not isinstance(paired_event_id, str) or not paired_event_id.strip():
                errors.append(f"Event {idx} idle_period must have a non-empty metadata.paired_event_id.")
            elif paired_event is None:
                errors.append(f"Event {idx} idle_period paired_event_id does not identify an existing event.")
            elif paired_event.get("event_type") == "idle_period":
                errors.append(f"Event {idx} idle_period paired_event_id must identify a non-idle event.")
            elif not isinstance(paired_event.get("metadata"), dict) or paired_event["metadata"].get("paired_event_id") != event.get("event_id"):
                errors.append(f"Event {idx} idle_period paired_event_id must be paired symmetrically.")
        elif isinstance(metadata, dict) and "paired_event_id" in metadata:
            paired_event_id = metadata["paired_event_id"]
            paired_event = events_by_id.get(paired_event_id) if isinstance(paired_event_id, str) else None
            if paired_event is None:
                errors.append(f"Event {idx} paired_event_id does not identify an existing event.")
            elif paired_event.get("event_type") != "idle_period":
                errors.append(f"Event {idx} paired_event_id must identify an idle_period event.")
            elif not isinstance(paired_event.get("metadata"), dict) or paired_event["metadata"].get("paired_event_id") != event.get("event_id"):
                errors.append(f"Event {idx} paired_event_id must be paired symmetrically.")

        if isinstance(event_type, str) and event_type in JIRA_EVENT_TYPES and (
            not isinstance(metadata, dict)
            or not isinstance(metadata.get("context_switched"), bool)
        ):
            errors.append(f"Event {idx} Jira metadata.context_switched must be a boolean.")

        missing = sorted(REQUIRED_KEYS - set(event.keys()))
        if missing:
            errors.append(f"Event {idx} missing keys: {missing}")
            continue

        for key in NON_EMPTY_STR_KEYS:
            val = event[key]
            if not isinstance(val, str) or not val.strip():
                errors.append(f"Event {idx} field '{key}' must be a non-empty string.")

        event_id = event["event_id"]
        if isinstance(event_id, str) and event_id.strip():
            if event_id in seen_ids:
                errors.append(f"Event {idx} has duplicate event_id: {event_id}")
            else:
                seen_ids.add(event_id)

        try:
            timestamps.append(parse_iso_utc(event["timestamp"]))
        except ValueError as exc:
            errors.append(f"Event {idx} has invalid timestamp: {exc}")

        duration = event["duration_sec"]
        if isinstance(duration, bool) or not isinstance(duration, int) or duration < 0:
            errors.append(f"Event {idx} has invalid duration_sec: {duration!r}")

        if event["source"] not in VALID_SOURCES:
            errors.append(f"Event {idx} has invalid source: {event['source']!r}")
        else:
            source_counts[event["source"]] += 1

        if event["category"] not in VALID_CATEGORIES:
            errors.append(f"Event {idx} has invalid category: {event['category']!r}")
        else:
            category_counts[event["category"]] += 1

        if not isinstance(event["is_interruption"], bool):
            errors.append(f"Event {idx} has invalid is_interruption: {event['is_interruption']!r}")
        else:
            interruption_counts[event["is_interruption"]] += 1

        if not isinstance(event["metadata"], dict):
            errors.append(f"Event {idx} field 'metadata' must be a JSON object.")

        if isinstance(event["developer_id"], str) and event["developer_id"].strip():
            developers.add(event["developer_id"])

    pr_opened = event_type_counts["pr_opened"]
    pr_merged = event_type_counts["pr_merged"]
    if strict_pr_balance and pr_opened != pr_merged:
        errors.append(
            "Dataset has unbalanced PR lifecycle counts: "
            f"{pr_opened} pr_opened vs {pr_merged} pr_merged."
        )
    elif not strict_pr_balance and pr_merged > pr_opened:
        errors.append(
            "Dataset has invalid PR lifecycle counts: "
            f"{pr_opened} pr_opened vs {pr_merged} pr_merged; "
            "pr_merged cannot exceed pr_opened."
        )

    summary: Dict[str, Any] = {
        "total_events": len(events),
        "unique_event_ids": len(seen_ids),
        "developers": sorted(developers),
        "by_source": dict(source_counts),
        "by_category": dict(category_counts),
        "interruptions": dict(interruption_counts),
        "is_chronological": timestamps == sorted(timestamps) if timestamps else False,
    }
    if timestamps:
        summary["time_range_utc"] = (
            min(timestamps).strftime("%Y-%m-%dT%H:%M:%SZ"),
            max(timestamps).strftime("%Y-%m-%dT%H:%M:%SZ"),
        )
    return errors, summary

_orig_validate_events = validate_events


def validate_events(
    events: Any, strict_pr_balance: bool = False
) -> Tuple[List[str], Dict[str, Any]]:
    errors, summary = _orig_validate_events(events, strict_pr_balance=strict_pr_balance)
    if isinstance(events, list):
        for idx, event in enumerate(events):
            if not isinstance(event, dict):
                continue
            event_type = event.get("event_type")
            if event_type not in {"issue_status_update", "issue_blocker_flagged"}:
                continue
            metadata = event.get("metadata")
            if not isinstance(metadata, dict):
                continue
            switched = metadata.get("context_switched")
            if type(switched) is not bool:
                continue
            switch_type = metadata.get("context_switch_type")
            event_label = event.get("event_id", f"index {idx}")
            if switched:
                if switch_type not in {"planned", "unplanned"}:
                    errors.append(
                        f"Event {event_label} ({event_type}) has context_switched=True "
                        "but missing/invalid metadata.context_switch_type "
                        f"(got {switch_type!r}; expected 'planned' or 'unplanned')."
                    )
            elif "context_switch_type" in metadata and switch_type is not None:
                errors.append(
                    f"Event {event_label} ({event_type}) has context_switched=False "
                    f"but unexpected metadata.context_switch_type={switch_type!r}."
                )
    return errors, summary



def validate_file(filepath: str, strict_pr_balance: bool = False) -> bool:
    path = Path(filepath)
    if not path.exists():
        print(f"[FAIL] File not found: {filepath}")
        return False

    try:
        with path.open("r", encoding="utf-8") as f:
            events = json.load(f)
    except json.JSONDecodeError as exc:
        print(f"[FAIL] Invalid JSON in {filepath}: {exc}")
        return False

    errors, summary = validate_events(events, strict_pr_balance=strict_pr_balance)
    if errors:
        print(f"[FAIL] {len(errors)} validation error(s) in {filepath}:")
        for err in errors[:10]:
            print(f"       - {err}")
        if len(errors) > 10:
            print(f"       ... and {len(errors) - 10} more error(s)")
        return False

    print(f"[PASS] Validated {summary['total_events']} events in {filepath}")
    print(f"       Unique IDs: {summary['unique_event_ids']} | Developers: {len(summary['developers'])}")
    print(f"       UTC Range: {summary['time_range_utc'][0]} -> {summary['time_range_utc'][1]} (Sorted: {summary['is_chronological']})")
    print(f"       By Source: {summary['by_source']}")
    print(f"       By Category: {summary['by_category']}")
    print(f"       Interruptions: {summary['interruptions']}")
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Validate a CogniStream event dataset.")
    parser.add_argument(
        "filepath",
        nargs="?",
        default="simulator/data/sample_events.json",
        help="Path to the event dataset JSON file.",
    )
    parser.add_argument(
        "--strict-pr-balance",
        action="store_true",
        help="Require pr_opened and pr_merged event counts to be equal.",
    )
    args = parser.parse_args()
    sys.exit(
        0
        if validate_file(args.filepath, strict_pr_balance=args.strict_pr_balance)
        else 1
    )
