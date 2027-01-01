import argparse
import hashlib
import json
import math
import random
import uuid
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    from simulator.schema import ActivityEvent
except ImportError:
    from schema import ActivityEvent

DEVELOPERS: List[Dict[str, str]] = [
    {"id": "DEV-01", "name": "Arjun Mehta", "role": "Backend Engineer", "profile": "flow_focused"},
    {"id": "DEV-02", "name": "Priya Nair", "role": "Data Engineer", "profile": "high_interruption"},
    {"id": "DEV-03", "name": "Karthik Rao", "role": "Frontend Engineer", "profile": "balanced"},
    {"id": "DEV-04", "name": "Sneha Iyer", "role": "Platform Lead", "profile": "high_interruption"},
]

TICKETS: List[str] = ["CS-101", "CS-102", "CS-103", "CS-104", "CS-105"]
FILES: List[Tuple[str, str]] = [
    ("flow_engine.py", "python"),
    ("clickhouse_loader.py", "python"),
    ("api_routes.py", "python"),
    ("FocusChart.tsx", "typescript"),
    ("InterruptionTimeline.tsx", "typescript"),
]
SLACK_CHANNELS: List[str] = ["#engineering", "#backend-alerts", "#standup", "#pr-reviews"]

DEFAULT_REPO = "RoshanLourdhu/CogniStream"
DEFAULT_SEED = 42
DEFAULT_SEED_STRATEGY = "sequential"
VALID_SEED_STRATEGIES: Tuple[str, ...] = ("sequential", "partitioned")
DEFAULT_OUTPUT_PATH = "simulator/data/sample_events.json"
DEFAULT_START_DATE = datetime(2026, 12, 14, 9, 0, 0, tzinfo=timezone.utc)

SOURCE_CHOICES: Tuple[str, ...] = ("slack", "jira", "github")
JIRA_EVENT_CHOICES: Tuple[str, ...] = ("issue_status_update", "issue_blocker_flagged")
GITHUB_INTERRUPTION_CHOICES: Tuple[str, ...] = ("pr_review", "pr_opened", "pr_merged")

DEFAULT_INTERRUPTION_PROBS: Dict[str, float] = {
    "flow_focused": 0.20,
    "balanced": 0.40,
    "high_interruption": 0.65,
}
DEFAULT_SOURCE_WEIGHTS: Dict[str, float] = {
    "slack": 0.55,
    "jira": 0.25,
    "github": 0.20,
}
DEFAULT_JIRA_EVENT_WEIGHTS: Dict[str, float] = {
    "issue_status_update": 0.75,
    "issue_blocker_flagged": 0.25,
}
DEFAULT_GITHUB_INTERRUPTION_WEIGHTS: Dict[str, float] = {
    "pr_review": 0.60,
    "pr_opened": 0.20,
    "pr_merged": 0.20,
}


def _validate_probability(name: str, value: float) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number between 0 and 1.")
    if not math.isfinite(value) or not (0.0 <= value <= 1.0):
        raise ValueError(f"{name} must be between 0 and 1 (got {value!r}).")


def _validate_weights(name: str, weights: Dict[str, float], expected_keys: Tuple[str, ...]) -> None:
    if set(weights.keys()) != set(expected_keys):
        raise ValueError(f"{name} keys must be exactly {list(expected_keys)}.")
    total = 0.0
    for key in expected_keys:
        val = weights[key]
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            raise ValueError(f"{name}[{key!r}] must be a non-negative number.")
        if not math.isfinite(val) or val < 0:
            raise ValueError(f"{name}[{key!r}] must be non-negative (got {val!r}).")
        total += float(val)
    if total <= 0.0:
        raise ValueError(f"{name} values must sum to a positive number.")


def _validate_seed(seed: Any) -> int:
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer.")
    return seed


def create_rng(seed: int) -> random.Random:
    return random.Random(_validate_seed(seed))


def derive_stream_seed(base_seed: int, *namespace: Any) -> int:
    _validate_seed(base_seed)
    payload = json.dumps(
        [base_seed, *namespace],
        separators=(",", ":"),
        ensure_ascii=True,
    )
    digest = hashlib.sha256(payload.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big")


def dataset_fingerprint(events: List[Dict[str, Any]]) -> str:
    canonical = json.dumps(
        events,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def parse_start_date(raw: str) -> datetime:
    text = raw.strip()
    if len(text) == 10 and text[4] == "-" and text[7] == "-":
        dt = datetime.strptime(text, "%Y-%m-%d").replace(hour=9, tzinfo=timezone.utc)
        return dt
    normalized = text[:-1] + "+00:00" if text.endswith("Z") else text
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("start_date must include timezone info (e.g. '2026-12-14' or '2026-12-14T09:00:00Z').")
    return dt.astimezone(timezone.utc)


@dataclass(frozen=True)
class SimulatorConfig:
    days: int = 5
    seed: int = DEFAULT_SEED
    start_date: datetime = DEFAULT_START_DATE
    workday_hours: int = 8
    start_jitter_max_minutes: int = 30
    repo: str = DEFAULT_REPO
    developers: Tuple[Dict[str, str], ...] = field(default_factory=lambda: tuple(DEVELOPERS))
    tickets: Tuple[str, ...] = field(default_factory=lambda: tuple(TICKETS))
    files: Tuple[Tuple[str, str], ...] = field(default_factory=lambda: tuple(FILES))
    slack_channels: Tuple[str, ...] = field(default_factory=lambda: tuple(SLACK_CHANNELS))
    interruption_probs: Dict[str, float] = field(default_factory=lambda: dict(DEFAULT_INTERRUPTION_PROBS))
    source_weights: Dict[str, float] = field(default_factory=lambda: dict(DEFAULT_SOURCE_WEIGHTS))
    jira_event_weights: Dict[str, float] = field(default_factory=lambda: dict(DEFAULT_JIRA_EVENT_WEIGHTS))
    github_interruption_weights: Dict[str, float] = field(
        default_factory=lambda: dict(DEFAULT_GITHUB_INTERRUPTION_WEIGHTS)
    )
    commit_after_deep_work_prob: float = 0.75
    commit_min_coding_sec: int = 2400
    seed_strategy: str = DEFAULT_SEED_STRATEGY

    def __post_init__(self) -> None:
        if isinstance(self.days, bool) or not isinstance(self.days, int) or self.days < 1:
            raise ValueError("days must be an integer >= 1.")
        _validate_seed(self.seed)
        if self.start_date.tzinfo is None or self.start_date.utcoffset() is None:
            raise ValueError("start_date must be timezone-aware.")
        if isinstance(self.workday_hours, bool) or not isinstance(self.workday_hours, int) or self.workday_hours < 1:
            raise ValueError("workday_hours must be an integer >= 1.")
        if (
            isinstance(self.start_jitter_max_minutes, bool)
            or not isinstance(self.start_jitter_max_minutes, int)
            or self.start_jitter_max_minutes < 0
        ):
            raise ValueError("start_jitter_max_minutes must be an integer >= 0.")
        if not isinstance(self.repo, str) or not self.repo.strip():
            raise ValueError("repo must be a non-empty string.")
        if not self.developers:
            raise ValueError("developers must not be empty.")
        if not self.tickets:
            raise ValueError("tickets must not be empty.")
        if not self.files:
            raise ValueError("files must not be empty.")
        if not self.slack_channels:
            raise ValueError("slack_channels must not be empty.")
        for profile, prob in self.interruption_probs.items():
            _validate_probability(f"interruption_probs[{profile!r}]", prob)
        for dev in self.developers:
            if not dev.get("id") or not dev.get("name"):
                raise ValueError("Each developer must define non-empty 'id' and 'name'.")
            if dev.get("profile") not in self.interruption_probs:
                raise ValueError(f"Unknown developer profile: {dev.get('profile')!r}.")
        _validate_weights("source_weights", self.source_weights, SOURCE_CHOICES)
        _validate_weights("jira_event_weights", self.jira_event_weights, JIRA_EVENT_CHOICES)
        _validate_weights(
            "github_interruption_weights",
            self.github_interruption_weights,
            GITHUB_INTERRUPTION_CHOICES,
        )
        _validate_probability("commit_after_deep_work_prob", self.commit_after_deep_work_prob)
        if (
            isinstance(self.commit_min_coding_sec, bool)
            or not isinstance(self.commit_min_coding_sec, int)
            or self.commit_min_coding_sec < 0
        ):
            raise ValueError("commit_min_coding_sec must be an integer >= 0.")
        if self.seed_strategy not in VALID_SEED_STRATEGIES:
            raise ValueError(
                f"seed_strategy must be one of {list(VALID_SEED_STRATEGIES)} "
                f"(got {self.seed_strategy!r})."
            )


def iso_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def next_event_id(rng: random.Random) -> str:
    return str(uuid.UUID(int=rng.getrandbits(128), version=4))


def create_developer_event(
    dev: Dict[str, str],
    timestamp: datetime,
    duration_sec: int,
    source: str,
    event_type: str,
    category: str,
    is_interruption: bool,
    context_tag: str,
    metadata: Dict[str, Any],
    rng: random.Random,
    event_id: Optional[str] = None,
) -> Dict[str, Any]:
    return ActivityEvent.create(
        developer_id=dev["id"],
        developer_name=dev["name"],
        timestamp=iso_utc(timestamp),
        duration_sec=duration_sec,
        source=source,
        event_type=event_type,
        category=category,
        is_interruption=is_interruption,
        context_tag=context_tag,
        metadata=metadata,
        event_id=event_id if event_id is not None else next_event_id(rng),
    )


def apply_context_switch_metadata(event: Dict[str, Any]) -> None:
    event_type = event.get("event_type")
    if event_type not in JIRA_EVENT_CHOICES:
        return
    metadata = event.get("metadata")
    if not isinstance(metadata, dict):
        return
    if metadata.get("context_switched") is True:
        metadata["context_switch_type"] = (
            "unplanned" if event_type == "issue_blocker_flagged" else "planned"
        )
    elif metadata.get("context_switched") is False:
        metadata.pop("context_switch_type", None)


def generate_slack_event(
    dev: Dict[str, str],
    timestamp: datetime,
    rng: random.Random,
    config: SimulatorConfig,
) -> Dict[str, Any]:
    duration = rng.randint(60, 420)
    channel = rng.choice(config.slack_channels)
    return create_developer_event(
        dev=dev,
        timestamp=timestamp,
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
        rng=rng,
    )


def generate_jira_event(
    dev: Dict[str, str],
    timestamp: datetime,
    current_ticket: str,
    rng: random.Random,
    config: SimulatorConfig,
) -> Tuple[Dict[str, Any], str]:
    duration = rng.randint(120, 480)
    new_ticket = rng.choice(config.tickets)
    switched = new_ticket != current_ticket
    event_type = rng.choices(
        JIRA_EVENT_CHOICES,
        weights=[config.jira_event_weights[k] for k in JIRA_EVENT_CHOICES],
    )[0]
    metadata: Dict[str, Any] = {
        "ticket_key": new_ticket,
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
    event = create_developer_event(
        dev=dev,
        timestamp=timestamp,
        duration_sec=duration,
        source="jira",
        event_type=event_type,
        category="task_management",
        is_interruption=True,
        context_tag=new_ticket,
        metadata=metadata,
        rng=rng,
    )
    return event, new_ticket


def generate_github_interruption_event(
    dev: Dict[str, str],
    timestamp: datetime,
    rng: random.Random,
    config: SimulatorConfig,
) -> Dict[str, Any]:
    duration = rng.randint(300, 900)
    event_type = rng.choices(
        GITHUB_INTERRUPTION_CHOICES,
        weights=[config.github_interruption_weights[k] for k in GITHUB_INTERRUPTION_CHOICES],
    )[0]
    pull_request_number = rng.randint(12, 48)
    metadata: Dict[str, Any] = {
        "repo": config.repo,
        "pull_request_number": pull_request_number,
    }
    if event_type == "pr_review":
        metadata.update({
            "comments_left": rng.randint(1, 6),
            "approved": rng.random() < 0.7,
        })
    return create_developer_event(
        dev=dev,
        timestamp=timestamp,
        duration_sec=duration,
        source="github",
        event_type=event_type,
        category="code_review",
        is_interruption=True,
        context_tag=f"PR-{pull_request_number}",
        metadata=metadata,
        rng=rng,
    )


def generate_idle_period_event(
    dev: Dict[str, str],
    interruption_event: Dict[str, Any],
    timestamp: datetime,
    current_ticket: str,
    rng: random.Random,
) -> Dict[str, Any]:
    idle_duration = rng.randint(60, 300)
    idle_event_id = next_event_id(rng)
    interruption_event["metadata"]["paired_event_id"] = idle_event_id
    return create_developer_event(
        dev=dev,
        timestamp=timestamp,
        duration_sec=idle_duration,
        source="vscode_activitywatch",
        event_type="idle_period",
        category="idle",
        is_interruption=False,
        context_tag=current_ticket,
        metadata={"paired_event_id": interruption_event["event_id"]},
        rng=rng,
        event_id=idle_event_id,
    )


def generate_coding_event(
    dev: Dict[str, str],
    timestamp: datetime,
    current_ticket: str,
    rng: random.Random,
    config: SimulatorConfig,
) -> Dict[str, Any]:
    coding_duration = rng.randint(1200, 4500)
    file_name, lang = rng.choice(config.files)
    return create_developer_event(
        dev=dev,
        timestamp=timestamp,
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
        rng=rng,
    )


def generate_git_commit_event(
    dev: Dict[str, str],
    timestamp: datetime,
    current_ticket: str,
    rng: random.Random,
    config: SimulatorConfig,
) -> Dict[str, Any]:
    commit_dur = rng.randint(30, 120)
    return create_developer_event(
        dev=dev,
        timestamp=timestamp,
        duration_sec=commit_dur,
        source="github",
        event_type="git_commit",
        category="deep_work",
        is_interruption=False,
        context_tag=current_ticket,
        metadata={
            "repo": config.repo,
            "branch": f"feat/{current_ticket.lower()}",
            "files_changed": rng.randint(1, 5),
        },
        rng=rng,
    )


def simulate_developer_day(
    dev: Dict[str, str],
    day_start: datetime,
    rng: random.Random,
    config: Optional[SimulatorConfig] = None,
) -> List[Dict[str, Any]]:
    cfg = config if config is not None else SimulatorConfig()
    events: List[Dict[str, Any]] = []
    current_time = day_start + timedelta(minutes=rng.randint(0, cfg.start_jitter_max_minutes))
    end_of_day = day_start + timedelta(hours=cfg.workday_hours)
    current_ticket = rng.choice(cfg.tickets)
    interruption_prob = cfg.interruption_probs[dev["profile"]]

    while current_time < end_of_day:
        if rng.random() < interruption_prob:
            source = rng.choices(
                SOURCE_CHOICES,
                weights=[cfg.source_weights[k] for k in SOURCE_CHOICES],
            )[0]
            if source == "slack":
                interruption_event = generate_slack_event(dev, current_time, rng, cfg)
            elif source == "jira":
                interruption_event, current_ticket = generate_jira_event(
                    dev, current_time, current_ticket, rng, cfg
                )
            else:
                interruption_event = generate_github_interruption_event(dev, current_time, rng, cfg)

            events.append(interruption_event)
            idle_event = generate_idle_period_event(
                dev=dev,
                interruption_event=interruption_event,
                timestamp=current_time + timedelta(seconds=interruption_event["duration_sec"]),
                current_ticket=current_ticket,
                rng=rng,
            )
            apply_context_switch_metadata(interruption_event)
            events.append(idle_event)
            current_time += timedelta(
                seconds=interruption_event["duration_sec"] + idle_event["duration_sec"]
            )
        else:
            coding_event = generate_coding_event(dev, current_time, current_ticket, rng, cfg)
            events.append(coding_event)
            current_time += timedelta(seconds=coding_event["duration_sec"])

            if (
                coding_event["duration_sec"] >= cfg.commit_min_coding_sec
                and rng.random() < cfg.commit_after_deep_work_prob
            ):
                commit_event = generate_git_commit_event(dev, current_time, current_ticket, rng, cfg)
                events.append(commit_event)
                current_time += timedelta(
                    seconds=commit_event["duration_sec"] + rng.randint(60, 240)
                )

    return events


def _resolve_config(
    days: Optional[int],
    seed: Optional[int],
    config: Optional[SimulatorConfig],
    seed_strategy: Optional[str] = None,
) -> SimulatorConfig:
    base_cfg = config if config is not None else SimulatorConfig()
    overrides: Dict[str, Any] = {}
    if days is not None:
        overrides["days"] = days
    if seed is not None:
        overrides["seed"] = seed
    if seed_strategy is not None:
        overrides["seed_strategy"] = seed_strategy
    return replace(base_cfg, **overrides) if overrides else base_cfg


def build_dataset(
    days: Optional[int] = None,
    seed: Optional[int] = None,
    config: Optional[SimulatorConfig] = None,
    seed_strategy: Optional[str] = None,
) -> List[Dict[str, Any]]:
    effective_cfg = _resolve_config(
        days=days,
        seed=seed,
        config=config,
        seed_strategy=seed_strategy,
    )
    start_date = effective_cfg.start_date.astimezone(timezone.utc)
    all_events: List[Dict[str, Any]] = []
    shared_rng = (
        create_rng(effective_cfg.seed)
        if effective_cfg.seed_strategy == "sequential"
        else None
    )

    for day_offset in range(effective_cfg.days):
        day_start = start_date + timedelta(days=day_offset)
        day_key = iso_utc(day_start)
        for dev in effective_cfg.developers:
            stream_rng = (
                shared_rng
                if shared_rng is not None
                else create_rng(derive_stream_seed(effective_cfg.seed, day_key, dev["id"]))
            )
            all_events.extend(
                simulate_developer_day(dev, day_start, stream_rng, config=effective_cfg)
            )

    all_events.sort(key=lambda e: e["timestamp"])
    return all_events


def generate_dataset(
    days: Optional[int] = None,
    seed: Optional[int] = None,
    output_path: str = DEFAULT_OUTPUT_PATH,
    config: Optional[SimulatorConfig] = None,
    seed_strategy: Optional[str] = None,
) -> List[Dict[str, Any]]:
    effective_cfg = _resolve_config(
        days=days,
        seed=seed,
        config=config,
        seed_strategy=seed_strategy,
    )
    all_events = build_dataset(config=effective_cfg)

    out_file = Path(output_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with out_file.open("w", encoding="utf-8") as f:
        json.dump(all_events, f, indent=2)

    print(f"Generated {len(all_events)} events across {effective_cfg.days} days -> {out_file}")
    return all_events


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="CogniStream Developer Activity Simulator")
    parser.add_argument("--days", type=int, default=5, help="Number of workdays to simulate")
    parser.add_argument(
        "--seed",
        type=int,
        default=DEFAULT_SEED,
        help=f"Random seed for reproducibility (default: {DEFAULT_SEED})",
    )
    parser.add_argument(
        "--seed-strategy",
        type=str,
        choices=VALID_SEED_STRATEGIES,
        default=DEFAULT_SEED_STRATEGY,
        help=(
            "RNG seeding mode: 'sequential' (default single stream) or "
            "'partitioned' (independent stream per UTC day and developer)"
        ),
    )
    parser.add_argument("--output", type=str, default=DEFAULT_OUTPUT_PATH, help="Output JSON path")
    parser.add_argument(
        "--start-date",
        type=str,
        default=None,
        help="Simulation start date in YYYY-MM-DD or ISO-8601 UTC format (default: 2026-12-14T09:00:00Z)",
    )
    parser.add_argument(
        "--repo",
        type=str,
        default=DEFAULT_REPO,
        help=f"GitHub repo slug stored in event metadata (default: {DEFAULT_REPO})",
    )
    parser.add_argument(
        "--show-fingerprint",
        action="store_true",
        help="Print deterministic SHA-256 fingerprint of the generated dataset",
    )
    args = parser.parse_args()

    try:
        cli_config = SimulatorConfig(
            days=args.days,
            seed=args.seed,
            start_date=parse_start_date(args.start_date) if args.start_date else DEFAULT_START_DATE,
            repo=args.repo,
            seed_strategy=args.seed_strategy,
        )
    except ValueError as exc:
        parser.error(str(exc))

    generated = generate_dataset(output_path=args.output, config=cli_config)
    if args.show_fingerprint:
        print(f"Fingerprint (sha256): {dataset_fingerprint(generated)}")
