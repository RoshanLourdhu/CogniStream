import argparse
import json
import random
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Dict, Any

try:
    from simulator.schema import ActivityEvent
except ImportError:
    from schema import ActivityEvent

DEVELOPERS = [
    {"id": "DEV-01", "name": "Arjun Mehta", "role": "Backend Engineer", "profile": "flow_focused"},
    {"id": "DEV-02", "name": "Priya Nair", "role": "Data Engineer", "profile": "high_interruption"},
    {"id": "DEV-03", "name": "Karthik Rao", "role": "Frontend Engineer", "profile": "balanced"},
    {"id": "DEV-04", "name": "Sneha Iyer", "role": "Platform Lead", "profile": "high_interruption"},
]

TICKETS = ["CS-101", "CS-102", "CS-103", "CS-104", "CS-105"]
FILES = [
    ("flow_engine.py", "python"),
    ("clickhouse_loader.py", "python"),
    ("api_routes.py", "python"),
    ("FocusChart.tsx", "typescript"),
    ("InterruptionTimeline.tsx", "typescript"),
]
SLACK_CHANNELS = ["#engineering", "#backend-alerts", "#standup", "#pr-reviews"]


def iso_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def next_event_id(rng: random.Random) -> str:
    return str(uuid.UUID(int=rng.getrandbits(128), version=4))


def simulate_developer_day(dev: Dict[str, str], day_start: datetime, rng: random.Random) -> List[Dict[str, Any]]:
    events: List[Dict[str, Any]] = []
    current_time = day_start + timedelta(minutes=rng.randint(0, 30))
    end_of_day = day_start + timedelta(hours=8)
    current_ticket = rng.choice(TICKETS)

    interruption_prob = {
        "flow_focused": 0.20,
        "balanced": 0.40,
        "high_interruption": 0.65,
    }[dev["profile"]]

    while current_time < end_of_day:
        if rng.random() < interruption_prob:
            source = rng.choices(["slack", "jira", "github"], weights=[0.55, 0.25, 0.20])[0]

            if source == "slack":
                duration = rng.randint(60, 420)
                channel = rng.choice(SLACK_CHANNELS)
                events.append(ActivityEvent.create(
                    developer_id=dev["id"],
                    developer_name=dev["name"],
                    timestamp=iso_utc(current_time),
                    duration_sec=duration,
                    source="slack",
                    event_type="slack_message_thread",
                    category="communication",
                    is_interruption=True,
                    context_tag=channel,
                    metadata={
                        "channel": channel,
                        "is_dm": rng.random() < 0.4,
                        "messages_sent": rng.randint(1, 5),
                    },
                    event_id=next_event_id(rng),
                ))
                interruption_event = events[-1]
            elif source == "jira":
                duration = rng.randint(120, 480)
                new_ticket = rng.choice(TICKETS)
                switched = new_ticket != current_ticket
                current_ticket = new_ticket
                event_type = rng.choices(
                    ["issue_status_update", "issue_blocker_flagged"],
                    weights=[0.75, 0.25],
                )[0]
                metadata = {
                    "ticket_key": current_ticket,
                    "context_switched": switched,
                }
                if event_type == "issue_status_update":
                    metadata["transition"] = rng.choice([
                        "In Progress -> Review",
                        "To Do -> In Progress",
                        "Comment Added",
                    ])
                else:
                    metadata["blocker_reason"] = rng.choice([
                        "Dependency unavailable",
                        "Awaiting clarification",
                        "Build failure",
                    ])
                events.append(ActivityEvent.create(
                    developer_id=dev["id"],
                    developer_name=dev["name"],
                    timestamp=iso_utc(current_time),
                    duration_sec=duration,
                    source="jira",
                    event_type=event_type,
                    category="task_management",
                    is_interruption=True,
                    context_tag=current_ticket,
                    metadata=metadata,
                    event_id=next_event_id(rng),
                ))
                interruption_event = events[-1]
            else:
                duration = rng.randint(300, 900)
                event_type = rng.choices(
                    ["pr_review", "pr_opened", "pr_merged"],
                    weights=[0.6, 0.2, 0.2],
                )[0]
                pull_request_number = rng.randint(12, 48)
                metadata = {
                    "repo": "RoshanLourdhu/CogniStream",
                    "pull_request_number": pull_request_number,
                }
                if event_type == "pr_review":
                    metadata.update({
                        "comments_left": rng.randint(1, 6),
                        "approved": rng.random() < 0.7,
                    })
                events.append(ActivityEvent.create(
                    developer_id=dev["id"],
                    developer_name=dev["name"],
                    timestamp=iso_utc(current_time),
                    duration_sec=duration,
                    source="github",
                    event_type=event_type,
                    category="code_review",
                    is_interruption=True,
                    context_tag=f"PR-{pull_request_number}",
                    metadata=metadata,
                    event_id=next_event_id(rng),
                ))
                interruption_event = events[-1]

            idle_duration = rng.randint(60, 300)
            idle_event_id = next_event_id(rng)
            interruption_event["metadata"]["paired_event_id"] = idle_event_id
            events.append(ActivityEvent.create(
                developer_id=dev["id"],
                developer_name=dev["name"],
                timestamp=iso_utc(current_time + timedelta(seconds=duration)),
                duration_sec=idle_duration,
                source="vscode_activitywatch",
                event_type="idle_period",
                category="idle",
                is_interruption=False,
                context_tag=current_ticket,
                metadata={"paired_event_id": interruption_event["event_id"]},
                event_id=idle_event_id,
            ))
            current_time += timedelta(seconds=duration + idle_duration)
        else:
            coding_duration = rng.randint(1200, 4500)
            file_name, lang = rng.choice(FILES)
            events.append(ActivityEvent.create(
                developer_id=dev["id"],
                developer_name=dev["name"],
                timestamp=iso_utc(current_time),
                duration_sec=coding_duration,
                source="vscode_activitywatch",
                event_type="active_coding",
                category="deep_work",
                is_interruption=False,
                context_tag=current_ticket,
                metadata={
                    "file_name": file_name,
                    "language": lang,
                    "keystrokes": int(coding_duration * rng.uniform(0.4, 0.9)),
                    "lines_modified": rng.randint(8, 85),
                },
                event_id=next_event_id(rng),
            ))
            current_time += timedelta(seconds=coding_duration)

            if coding_duration >= 2400 and rng.random() < 0.75:
                commit_dur = rng.randint(30, 120)
                events.append(ActivityEvent.create(
                    developer_id=dev["id"],
                    developer_name=dev["name"],
                    timestamp=iso_utc(current_time),
                    duration_sec=commit_dur,
                    source="github",
                    event_type="git_commit",
                    category="deep_work",
                    is_interruption=False,
                    context_tag=current_ticket,
                    metadata={
                        "repo": "RoshanLourdhu/CogniStream",
                        "branch": f"feat/{current_ticket.lower()}",
                        "files_changed": rng.randint(1, 5),
                    },
                    event_id=next_event_id(rng),
                ))
                current_time += timedelta(seconds=commit_dur + rng.randint(60, 240))

    return events


def build_dataset(days: int = 5, seed: int = 42) -> List[Dict[str, Any]]:
    rng = random.Random(seed)
    start_date = datetime(2026, 12, 14, 9, 0, 0, tzinfo=timezone.utc)
    all_events: List[Dict[str, Any]] = []

    for day_offset in range(days):
        day_start = start_date + timedelta(days=day_offset)
        for dev in DEVELOPERS:
            all_events.extend(simulate_developer_day(dev, day_start, rng))

    all_events.sort(key=lambda e: e["timestamp"])
    return all_events

_orig_build_dataset = build_dataset


def build_dataset(*args, **kwargs):
    events = _orig_build_dataset(*args, **kwargs)
    for event in events:
        event_type = event.get("event_type")
        if event_type in {"issue_status_update", "issue_blocker_flagged"}:
            metadata = event.get("metadata")
            if isinstance(metadata, dict):
                if metadata.get("context_switched") is True:
                    metadata["context_switch_type"] = (
                        "unplanned"
                        if event_type == "issue_blocker_flagged"
                        else "planned"
                    )
                elif metadata.get("context_switched") is False:
                    metadata.pop("context_switch_type", None)
    return events



def generate_dataset(days: int = 5, seed: int = 42, output_path: str = "simulator/data/sample_events.json") -> List[Dict[str, Any]]:
    all_events = build_dataset(days=days, seed=seed)

    out_file = Path(output_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with out_file.open("w", encoding="utf-8") as f:
        json.dump(all_events, f, indent=2)

    print(f"Generated {len(all_events)} events across {days} days -> {out_file}")
    return all_events


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="CogniStream Developer Activity Simulator")
    parser.add_argument("--days", type=int, default=5, help="Number of workdays to simulate")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducibility")
    parser.add_argument("--output", type=str, default="simulator/data/sample_events.json", help="Output JSON path")
    args = parser.parse_args()

    generate_dataset(days=args.days, seed=args.seed, output_path=args.output)
