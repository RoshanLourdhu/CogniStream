import json
import sys
from pathlib import Path
from collections import Counter
from schema import VALID_SOURCES, VALID_CATEGORIES

REQUIRED_KEYS = {
    "event_id", "developer_id", "developer_name", "timestamp",
    "duration_sec", "source", "event_type", "category",
    "is_interruption", "context_tag", "metadata"
}


def validate_file(filepath: str) -> bool:
    path = Path(filepath)
    if not path.exists():
        print(f"[FAIL] File not found: {filepath}")
        return False

    with path.open("r", encoding="utf-8") as f:
        events = json.load(f)

    if not isinstance(events, list) or len(events) == 0:
        print("[FAIL] Dataset must be a non-empty JSON list.")
        return False

    source_counts = Counter()
    interruption_counts = Counter()

    for idx, event in enumerate(events):
        missing = REQUIRED_KEYS - set(event.keys())
        if missing:
            print(f"[FAIL] Event {idx} missing keys: {missing}")
            return False
        if event["source"] not in VALID_SOURCES:
            print(f"[FAIL] Event {idx} has invalid source: {event['source']}")
            return False
        if event["category"] not in VALID_CATEGORIES:
            print(f"[FAIL] Event {idx} has invalid category: {event['category']}")
            return False
        if not isinstance(event["duration_sec"], int) or event["duration_sec"] < 0:
            print(f"[FAIL] Event {idx} has invalid duration_sec: {event['duration_sec']}")
            return False

        source_counts[event["source"]] += 1
        interruption_counts[event["is_interruption"]] += 1

    print(f"[PASS] Validated {len(events)} events in {filepath}")
    print(f"       By Source: {dict(source_counts)}")
    print(f"       Interruptions: {dict(interruption_counts)}")
    return True


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "simulator/data/sample_events.json"
    sys.exit(0 if validate_file(target) else 1)
