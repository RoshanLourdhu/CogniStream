import argparse
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

try:
    from simulator.schema import (
        JIRA_EVENT_TYPES,
        KNOWN_EVENT_RULES,
        NON_EMPTY_STR_KEYS,
        REQUIRED_KEYS,
        VALID_CATEGORIES,
        VALID_CONTEXT_SWITCH_TYPES,
        VALID_SOURCES,
        parse_iso_utc,
    )
except ImportError:
    from schema import (
        JIRA_EVENT_TYPES,
        KNOWN_EVENT_RULES,
        NON_EMPTY_STR_KEYS,
        REQUIRED_KEYS,
        VALID_CATEGORIES,
        VALID_CONTEXT_SWITCH_TYPES,
        VALID_SOURCES,
        parse_iso_utc,
    )


def _event_label(idx: int, event: Dict[str, Any]) -> str:
    event_id = event.get("event_id")
    if isinstance(event_id, str) and event_id.strip():
        return event_id
    return f"index {idx}"


def _collect_event_index(
    events: List[Any],
) -> Tuple[Dict[str, Dict[str, Any]], Set[str], Counter]:
    events_by_id: Dict[str, Dict[str, Any]] = {}
    duplicate_ids: Set[str] = set()
    event_type_counts: Counter = Counter()

    for event in events:
        if not isinstance(event, dict):
            continue
        event_id = event.get("event_id")
        if isinstance(event_id, str) and event_id.strip():
            if event_id in events_by_id:
                duplicate_ids.add(event_id)
            else:
                events_by_id[event_id] = event
        event_type = event.get("event_type")
        if isinstance(event_type, str):
            event_type_counts[event_type] += 1

    return events_by_id, duplicate_ids, event_type_counts


def _validate_pairing(
    idx: int,
    event: Dict[str, Any],
    events_by_id: Dict[str, Dict[str, Any]],
    duplicate_ids: Set[str],
    errors: List[str],
) -> None:
    event_type = event.get("event_type")
    metadata = event.get("metadata")
    if not isinstance(metadata, dict):
        return

    is_idle = event_type == "idle_period"
    if not is_idle and "paired_event_id" not in metadata:
        return

    prefix = f"Event {idx} idle_period" if is_idle else f"Event {idx}"
    paired_event_id = metadata.get("paired_event_id")
    if not isinstance(paired_event_id, str) or not paired_event_id.strip():
        errors.append(f"{prefix} must have a non-empty metadata.paired_event_id.")
        return

    if paired_event_id in duplicate_ids:
        errors.append(f"{prefix} paired_event_id references duplicate event_id '{paired_event_id}'.")
        return

    paired_event = events_by_id.get(paired_event_id)
    if paired_event is None:
        errors.append(f"{prefix} paired_event_id does not identify an existing event.")
        return

    if is_idle and paired_event.get("event_type") == "idle_period":
        errors.append(f"{prefix} paired_event_id must identify a non-idle event.")
        return
    if not is_idle and paired_event.get("event_type") != "idle_period":
        errors.append(f"{prefix} paired_event_id must identify an idle_period event.")
        return

    paired_meta = paired_event.get("metadata")
    if not isinstance(paired_meta, dict) or paired_meta.get("paired_event_id") != event.get("event_id"):
        errors.append(f"{prefix} paired_event_id must be paired symmetrically.")


def _validate_jira_metadata(
    idx: int,
    event: Dict[str, Any],
    context_switch_type_counts: Counter,
    errors: List[str],
) -> None:
    event_type = event.get("event_type")
    if not isinstance(event_type, str) or event_type not in JIRA_EVENT_TYPES:
        return

    metadata = event.get("metadata")
    if not isinstance(metadata, dict):
        return

    switched = metadata.get("context_switched")
    if not isinstance(switched, bool):
        errors.append(f"Event {idx} Jira metadata.context_switched must be a boolean.")
        return

    switch_type = metadata.get("context_switch_type")
    event_label = _event_label(idx, event)
    if switched:
        if switch_type not in VALID_CONTEXT_SWITCH_TYPES:
            errors.append(
                f"Event {event_label} ({event_type}) has context_switched=True "
                "but missing/invalid metadata.context_switch_type "
                f"(got {switch_type!r}; expected 'planned' or 'unplanned')."
            )
        else:
            context_switch_type_counts[switch_type] += 1
    elif "context_switch_type" in metadata and switch_type is not None:
        errors.append(
            f"Event {event_label} ({event_type}) has context_switched=False "
            f"but unexpected metadata.context_switch_type={switch_type!r}."
        )
    else:
        context_switch_type_counts["false"] += 1


def _validate_event_type_rule(idx: int, event: Dict[str, Any], errors: List[str]) -> None:
    event_type = event.get("event_type")
    if not isinstance(event_type, str) or event_type not in KNOWN_EVENT_RULES:
        return
    expected_source, expected_category = KNOWN_EVENT_RULES[event_type]
    actual_source = event.get("source")
    actual_category = event.get("category")
    if actual_source != expected_source:
        errors.append(
            f"Event {idx} ({event_type}) has unexpected source {actual_source!r}; "
            f"expected {expected_source!r}."
        )
    if actual_category != expected_category:
        errors.append(
            f"Event {idx} ({event_type}) has unexpected category {actual_category!r}; "
            f"expected {expected_category!r}."
        )


def _validate_pr_lifecycle(
    event_type_counts: Counter,
    strict_pr_balance: bool,
    errors: List[str],
) -> None:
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


def validate_events(
    events: Any,
    strict_pr_balance: bool = False,
    strict_event_types: bool = False,
) -> Tuple[List[str], Dict[str, Any]]:
    if not isinstance(events, list) or len(events) == 0:
        return ["Dataset must be a non-empty JSON list."], {}

    errors: List[str] = []
    seen_ids: Set[str] = set()
    developers: Set[str] = set()
    timestamps: List[datetime] = []
    source_counts: Counter = Counter()
    category_counts: Counter = Counter()
    interruption_counts: Counter = Counter()
    context_switch_type_counts: Counter = Counter()

    events_by_id, duplicate_ids, event_type_counts = _collect_event_index(events)

    for idx, event in enumerate(events):
        if not isinstance(event, dict):
            errors.append(f"Event {idx} must be a JSON object.")
            continue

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

        if strict_event_types:
            _validate_event_type_rule(idx, event, errors)

        _validate_pairing(idx, event, events_by_id, duplicate_ids, errors)
        _validate_jira_metadata(idx, event, context_switch_type_counts, errors)

    _validate_pr_lifecycle(event_type_counts, strict_pr_balance, errors)

    summary: Dict[str, Any] = {
        "total_events": len(events),
        "unique_event_ids": len(seen_ids),
        "developers": sorted(developers),
        "by_source": dict(source_counts),
        "by_category": dict(category_counts),
        "by_event_type": dict(event_type_counts),
        "interruptions": dict(interruption_counts),
        "context_switch_types": dict(context_switch_type_counts),
        "is_chronological": timestamps == sorted(timestamps) if timestamps else False,
    }
    if timestamps:
        summary["time_range_utc"] = (
            min(timestamps).strftime("%Y-%m-%dT%H:%M:%SZ"),
            max(timestamps).strftime("%Y-%m-%dT%H:%M:%SZ"),
        )
    return errors, summary


def _reject_json_constant(token: str) -> Any:
    raise ValueError(f"Non-standard JSON constant {token!r} is not allowed.")


def validate_file(
    filepath: str,
    strict_pr_balance: bool = False,
    strict_event_types: bool = False,
) -> bool:
    path = Path(filepath)
    if not path.exists():
        print(f"[FAIL] File not found: {filepath}")
        return False
    if not path.is_file():
        print(f"[FAIL] Path is not a file: {filepath}")
        return False

    try:
        with path.open("r", encoding="utf-8") as f:
            events = json.load(f, parse_constant=_reject_json_constant)
    except json.JSONDecodeError as exc:
        print(f"[FAIL] Invalid JSON in {filepath}: {exc}")
        return False
    except UnicodeDecodeError as exc:
        print(f"[FAIL] Invalid UTF-8 encoding in {filepath}: {exc}")
        return False
    except ValueError as exc:
        print(f"[FAIL] Invalid JSON value in {filepath}: {exc}")
        return False
    except OSError as exc:
        print(f"[FAIL] Unable to read {filepath}: {exc}")
        return False

    errors, summary = validate_events(
        events,
        strict_pr_balance=strict_pr_balance,
        strict_event_types=strict_event_types,
    )
    if errors:
        print(f"[FAIL] {len(errors)} validation error(s) in {filepath}:")
        for err in errors[:10]:
            print(f"       - {err}")
        if len(errors) > 10:
            print(f"       ... and {len(errors) - 10} more error(s)")
        return False

    print(f"[PASS] Validated {summary['total_events']} events in {filepath}")
    print(f"       Unique IDs: {summary['unique_event_ids']} | Developers: {len(summary['developers'])}")
    if "time_range_utc" in summary:
        print(
            f"       UTC Range: {summary['time_range_utc'][0]} -> "
            f"{summary['time_range_utc'][1]} (Sorted: {summary['is_chronological']})"
        )
    print(f"       By Source: {summary['by_source']}")
    print(f"       By Category: {summary['by_category']}")
    print(f"       By Event Type: {summary['by_event_type']}")
    print(f"       Interruptions: {summary['interruptions']}")
    if summary.get("context_switch_types"):
        print(f"       Context Switches: {summary['context_switch_types']}")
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
    parser.add_argument(
        "--strict-event-types",
        action="store_true",
        help="Require known simulator event_type values to match expected source and category.",
    )
    args = parser.parse_args()
    sys.exit(
        0
        if validate_file(
            args.filepath,
            strict_pr_balance=args.strict_pr_balance,
            strict_event_types=args.strict_event_types,
        )
        else 1
    )
