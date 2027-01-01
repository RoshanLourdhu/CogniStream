import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from schema import ActivityEvent
from activity_simulator import generate_dataset
from simulator.activity_simulator import build_dataset
from validate_data import validate_events, validate_file


class TestCogniStreamSimulator(unittest.TestCase):
    def make_event(self, event_id, event_type, metadata=None):
        return ActivityEvent.create(
            developer_id="DEV-01",
            developer_name="Arjun Mehta",
            timestamp="2026-12-16T10:00:00Z",
            duration_sec=60,
            source="vscode_activitywatch",
            event_type=event_type,
            category="deep_work",
            is_interruption=False,
            context_tag="CS-101",
            metadata=metadata,
            event_id=event_id,
        )

    def test_valid_event_creation(self):
        event = ActivityEvent.create(
            developer_id="DEV-01",
            developer_name="Arjun Mehta",
            timestamp="2026-12-16T10:00:00Z",
            duration_sec=1800,
            source="vscode_activitywatch",
            event_type="active_coding",
            category="deep_work",
            is_interruption=False,
            context_tag="CS-101",
            metadata={"language": "python"},
        )
        self.assertEqual(event["source"], "vscode_activitywatch")
        self.assertFalse(event["is_interruption"])

    def test_rejects_invalid_source_and_negative_duration(self):
        with self.assertRaises(ValueError):
            ActivityEvent.create("DEV-01", "Arjun", "2026-12-16T10:00:00Z", 60, "invalid_tool", "ping", "deep_work", False, "CS-101")
        with self.assertRaises(ValueError):
            ActivityEvent.create("DEV-01", "Arjun", "2026-12-16T10:00:00Z", -10, "slack", "msg", "communication", True, "#general")

    def test_deterministic_ids_and_uniqueness(self):
        batch_a = build_dataset(days=2, seed=99)
        batch_b = build_dataset(days=2, seed=99)
        ids_a = [e["event_id"] for e in batch_a]
        ids_b = [e["event_id"] for e in batch_b]
        self.assertEqual(ids_a, ids_b)
        self.assertEqual(len(ids_a), len(set(ids_a)))

    def test_generate_dataset_and_validation(self):
        test_out = "simulator/data/test_events.json"
        batch = generate_dataset(days=2, seed=9, output_path=test_out)
        self.assertGreater(len(batch), 0)
        self.assertTrue(validate_file(test_out))

    def test_idle_period_pairing_must_be_present_and_symmetric(self):
        idle = self.make_event("idle-1", "idle_period")
        other = self.make_event("event-1", "slack_message_thread")
        cases = [
            [idle, other],
            [
                self.make_event(
                    "idle-1", "idle_period", {"paired_event_id": "missing"}
                ),
                other,
            ],
            [
                self.make_event(
                    "idle-1", "idle_period", {"paired_event_id": "event-1"}
                ),
                other,
            ],
            [
                self.make_event(
                    "idle-1", "idle_period", {"paired_event_id": "event-1"}
                ),
                self.make_event(
                    "event-1", "slack_message_thread", {"paired_event_id": "other"}
                ),
            ],
        ]
        for events in cases:
            with self.subTest(events=events):
                errors, _ = validate_events(events)
                self.assertTrue(errors)

    def test_pr_balance_default_allows_in_flight_prs(self):
        events = [
            self.make_event("opened-1", "pr_opened"),
            self.make_event("opened-2", "pr_opened"),
            self.make_event("merged-1", "pr_merged"),
        ]
        errors, _ = validate_events(events, strict_pr_balance=False)
        self.assertEqual(errors, [])
        self.assertEqual(validate_events(build_dataset(days=2, seed=99))[0], [])

    def test_pr_balance_default_rejects_more_merges_than_openings(self):
        events = [
            self.make_event("opened", "pr_opened"),
            self.make_event("merged-1", "pr_merged"),
            self.make_event("merged-2", "pr_merged"),
        ]
        errors, _ = validate_events(events, strict_pr_balance=False)
        self.assertTrue(
            any("pr_merged cannot exceed pr_opened" in error for error in errors)
        )

    def test_strict_pr_balance_requires_equal_counts(self):
        unbalanced_events = [
            self.make_event("opened", "pr_opened"),
        ]
        errors, _ = validate_events(unbalanced_events, strict_pr_balance=True)
        self.assertTrue(
            any("1 pr_opened vs 0 pr_merged" in error for error in errors)
        )

        balanced_events = [
            self.make_event("opened", "pr_opened"),
            self.make_event("merged", "pr_merged"),
        ]
        errors, _ = validate_events(balanced_events, strict_pr_balance=True)
        self.assertEqual(errors, [])

    def test_jira_events_require_boolean_context_switched_metadata(self):
        cases = [
            self.make_event("status-missing", "issue_status_update"),
            self.make_event(
                "blocker-invalid",
                "issue_blocker_flagged",
                {"context_switched": "false"},
            ),
        ]
        for event in cases:
            with self.subTest(event_type=event["event_type"]):
                errors, _ = validate_events([event])
                self.assertTrue(any("context_switched" in error for error in errors))

    def test_valid_minimal_paired_and_balanced_dataset(self):
        events = [
            self.make_event(
                "activity-1",
                "slack_message_thread",
                {"paired_event_id": "idle-1"},
            ),
            self.make_event(
                "idle-1",
                "idle_period",
                {"paired_event_id": "activity-1"},
            ),
            self.make_event("opened-1", "pr_opened"),
            self.make_event("merged-1", "pr_merged"),
            self.make_event(
                "jira-1",
                "issue_status_update",
                {"context_switched": False},
            ),
        ]
        errors, _ = validate_events(events)
        self.assertEqual(errors, [])

class TestSimulatorConfigAndReusableHelpers(unittest.TestCase):
    def test_default_config_matches_default_dataset(self):
        from simulator.activity_simulator import SimulatorConfig, build_dataset

        default_events = build_dataset()
        config_events = build_dataset(config=SimulatorConfig())
        self.assertEqual(default_events, config_events)
        errors, _ = validate_events(config_events)
        self.assertEqual(errors, [])

    def test_custom_config_start_date_repo_and_developers(self):
        from simulator.activity_simulator import SimulatorConfig, build_dataset, parse_start_date

        custom_cfg = SimulatorConfig(
            days=2,
            seed=17,
            start_date=parse_start_date("2027-01-04"),
            repo="RoshanLourdhu/CogniStream-Sandbox",
            developers=({"id": "DEV-01", "name": "Arjun Mehta", "role": "Backend Engineer", "profile": "balanced"},),
            workday_hours=6,
        )
        events = build_dataset(config=custom_cfg)
        errors, summary = validate_events(events)
        self.assertEqual(errors, [])
        self.assertEqual(summary["developers"], ["DEV-01"])
        self.assertTrue(summary["time_range_utc"][0].startswith("2027-01-04T"))
        github_events = [e for e in events if e["source"] == "github"]
        for event in github_events:
            self.assertEqual(event["metadata"]["repo"], "RoshanLourdhu/CogniStream-Sandbox")

    def test_config_validation_rejects_invalid_values(self):
        from datetime import datetime
        from simulator.activity_simulator import SimulatorConfig, parse_start_date

        with self.assertRaises(ValueError):
            SimulatorConfig(days=0)
        with self.assertRaises(ValueError):
            SimulatorConfig(start_date=datetime(2026, 12, 14, 9, 0, 0))
        with self.assertRaises(ValueError):
            parse_start_date("2026-12-14T09:00:00")
        with self.assertRaises(ValueError):
            SimulatorConfig(
                developers=({"id": "DEV-99", "name": "Test Dev", "profile": "unknown"},)
            )
        with self.assertRaises(ValueError):
            SimulatorConfig(source_weights={"slack": 0.0, "jira": 0.0, "github": 0.0})
        with self.assertRaises(ValueError):
            SimulatorConfig(commit_after_deep_work_prob=1.5)

    def test_reusable_event_helpers_and_context_switch_metadata(self):
        import random
        from datetime import datetime, timezone
        from simulator.activity_simulator import (
            SimulatorConfig,
            apply_context_switch_metadata,
            generate_coding_event,
            generate_git_commit_event,
            generate_github_interruption_event,
            generate_idle_period_event,
            generate_jira_event,
            generate_slack_event,
        )

        cfg = SimulatorConfig()
        dev = cfg.developers[0]
        rng = random.Random(7)
        ts = datetime(2026, 12, 14, 9, 0, 0, tzinfo=timezone.utc)

        slack = generate_slack_event(dev, ts, rng, cfg)
        slack_idle = generate_idle_period_event(dev, slack, ts, "CS-101", rng)
        jira, next_ticket = generate_jira_event(dev, ts, "CS-101", rng, cfg)
        jira_idle = generate_idle_period_event(dev, jira, ts, next_ticket, rng)
        apply_context_switch_metadata(jira)
        gh = generate_github_interruption_event(dev, ts, rng, cfg)
        coding = generate_coding_event(dev, ts, next_ticket, rng, cfg)
        commit = generate_git_commit_event(dev, ts, next_ticket, rng, cfg)

        self.assertEqual(slack["metadata"]["paired_event_id"], slack_idle["event_id"])
        self.assertEqual(jira["metadata"]["paired_event_id"], jira_idle["event_id"])
        self.assertEqual(gh["metadata"]["repo"], cfg.repo)
        self.assertEqual(coding["event_type"], "active_coding")
        self.assertEqual(commit["event_type"], "git_commit")

        planned = {"event_type": "issue_status_update", "metadata": {"context_switched": True}}
        apply_context_switch_metadata(planned)
        self.assertEqual(planned["metadata"]["context_switch_type"], "planned")

        unplanned = {"event_type": "issue_blocker_flagged", "metadata": {"context_switched": True}}
        apply_context_switch_metadata(unplanned)
        self.assertEqual(unplanned["metadata"]["context_switch_type"], "unplanned")

        not_switched = {
            "event_type": "issue_status_update",
            "metadata": {"context_switched": False, "context_switch_type": "planned"},
        }
        apply_context_switch_metadata(not_switched)
        self.assertNotIn("context_switch_type", not_switched["metadata"])

class TestSchemaValidationAndErrorHandling(unittest.TestCase):
    def _base_kwargs(self):
        return {
            "developer_id": "DEV-01",
            "developer_name": "Arjun Mehta",
            "timestamp": "2026-12-16T10:00:00Z",
            "duration_sec": 120,
            "source": "vscode_activitywatch",
            "event_type": "active_coding",
            "category": "deep_work",
            "is_interruption": False,
            "context_tag": "CS-101",
            "metadata": {"language": "python"},
            "event_id": "evt-1",
        }

    def test_activity_event_create_rejects_invalid_field_types_and_values(self):
        bad_overrides = [
            {"event_id": "   "},
            {"event_id": 123},
            {"developer_id": ""},
            {"developer_name": "  "},
            {"event_type": ""},
            {"context_tag": None},
            {"duration_sec": True},
            {"duration_sec": 12.5},
            {"is_interruption": "false"},
            {"metadata": []},
            {"metadata": "bad"},
            {"timestamp": "2026-12-16"},
            {"timestamp": "2026-12-16T10:00:00"},
            {"timestamp": "2026-12-16T10:00:00+05:30Z"},
            {"timestamp": " 2026-12-16T10:00:00Z "},
            {"timestamp": "2026-02-30T10:00:00Z"},
        ]
        for override in bad_overrides:
            kwargs = self._base_kwargs()
            kwargs.update(override)
            with self.subTest(override=override):
                with self.assertRaises(ValueError):
                    ActivityEvent.create(**kwargs)

    def test_activity_event_create_copies_metadata(self):
        meta = {"language": "python"}
        kwargs = self._base_kwargs()
        kwargs["metadata"] = meta
        event = ActivityEvent.create(**kwargs)
        meta["language"] = "rust"
        self.assertEqual(event["metadata"]["language"], "python")

    def test_validate_events_missing_keys_avoids_cascading_errors(self):
        errors, _ = validate_events([{"event_type": "idle_period"}, "not-an-object"])
        self.assertEqual(len(errors), 2)
        self.assertIn("missing keys", errors[0])
        self.assertIn("must be a JSON object", errors[1])

    def test_validate_events_rejects_bad_types_and_duplicate_pairing_ids(self):
        idle = ActivityEvent.create(
            "DEV-01", "Arjun Mehta", "2026-12-16T10:00:00Z", 60,
            "vscode_activitywatch", "idle_period", "idle", False, "CS-101",
            {"paired_event_id": "dup-1"}, "idle-1",
        )
        dup_a = ActivityEvent.create(
            "DEV-01", "Arjun Mehta", "2026-12-16T10:01:00Z", 60,
            "slack", "slack_message_thread", "communication", True, "#eng",
            {"paired_event_id": "idle-1"}, "dup-1",
        )
        dup_b = dict(dup_a)
        non_idle_bad_pair = ActivityEvent.create(
            "DEV-01", "Arjun Mehta", "2026-12-16T10:02:00Z", 60,
            "slack", "slack_message_thread", "communication", True, "#eng",
            {"paired_event_id": "   "}, "slack-bad",
        )
        bad_fields = dict(non_idle_bad_pair)
        bad_fields["event_id"] = "bad-fields"
        bad_fields["metadata"] = {}
        bad_fields["duration_sec"] = True
        bad_fields["timestamp"] = "2026-12-16T10:02:00+05:30Z"

        errors, _ = validate_events([idle, dup_a, dup_b, non_idle_bad_pair, bad_fields])
        self.assertTrue(any("duplicate event_id" in e for e in errors))
        self.assertTrue(any("references duplicate event_id" in e for e in errors))
        self.assertTrue(any("non-empty metadata.paired_event_id" in e for e in errors))
        self.assertTrue(any("invalid duration_sec" in e for e in errors))
        self.assertTrue(any("invalid timestamp" in e for e in errors))

    def test_validate_events_strict_event_types(self):
        good_dataset = build_dataset(days=5, seed=42)
        self.assertEqual(validate_events(good_dataset, strict_event_types=True)[0], [])

        mismatched = ActivityEvent.create(
            "DEV-01", "Arjun Mehta", "2026-12-16T10:00:00Z", 120,
            "slack", "active_coding", "communication", False, "CS-101", {}, "bad-1",
        )
        custom_event = ActivityEvent.create(
            "DEV-01", "Arjun Mehta", "2026-12-16T10:01:00Z", 60,
            "github", "custom_repo_event", "deep_work", False, "CS-101", {}, "custom-1",
        )
        self.assertEqual(validate_events([mismatched, custom_event], strict_event_types=False)[0], [])
        strict_errors, _ = validate_events([mismatched, custom_event], strict_event_types=True)
        self.assertEqual(len(strict_errors), 2)
        self.assertTrue(any("unexpected source" in e for e in strict_errors))
        self.assertTrue(any("unexpected category" in e for e in strict_errors))

    def test_validate_file_error_handling(self):
        import json
        import tempfile

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            self.assertFalse(validate_file(str(tmp / "does_not_exist.json")))
            self.assertFalse(validate_file(str(tmp)))

            bad_utf8 = tmp / "bad_utf8.json"
            bad_utf8.write_bytes(b"\xff\xfe\x00")
            self.assertFalse(validate_file(str(bad_utf8)))

            bad_json = tmp / "bad.json"
            bad_json.write_text("{not json", encoding="utf-8")
            self.assertFalse(validate_file(str(bad_json)))

            nan_json = tmp / "nan.json"
            nan_json.write_text("[NaN]", encoding="utf-8")
            self.assertFalse(validate_file(str(nan_json)))

            empty_list = tmp / "empty.json"
            empty_list.write_text("[]", encoding="utf-8")
            self.assertFalse(validate_file(str(empty_list)))

            valid_file = tmp / "valid.json"
            valid_file.write_text(json.dumps(build_dataset(days=2, seed=9)), encoding="utf-8")
            self.assertTrue(validate_file(str(valid_file), strict_event_types=True))

    def test_validate_events_summary_includes_event_types_and_context_switches(self):
        events = [
            ActivityEvent.create(
                "DEV-01", "Arjun Mehta", "2026-12-16T10:00:00Z", 60,
                "jira", "issue_status_update", "task_management", True, "CS-101",
                {"context_switched": True, "context_switch_type": "planned"}, "j-1",
            ),
            ActivityEvent.create(
                "DEV-01", "Arjun Mehta", "2026-12-16T10:05:00Z", 60,
                "jira", "issue_blocker_flagged", "task_management", True, "CS-102",
                {"context_switched": True, "context_switch_type": "unplanned"}, "j-2",
            ),
            ActivityEvent.create(
                "DEV-01", "Arjun Mehta", "2026-12-16T10:10:00Z", 60,
                "jira", "issue_status_update", "task_management", True, "CS-102",
                {"context_switched": False}, "j-3",
            ),
        ]
        errors, summary = validate_events(events, strict_event_types=True)
        self.assertEqual(errors, [])
        self.assertEqual(summary["by_event_type"], {"issue_status_update": 2, "issue_blocker_flagged": 1})
        self.assertEqual(summary["context_switch_types"], {"planned": 1, "unplanned": 1, "false": 1})

class TestConfigurableSeedReproducibility(unittest.TestCase):
    def test_sequential_seed_reproducibility_and_distinct_seeds(self):
        from simulator.activity_simulator import SimulatorConfig, build_dataset, dataset_fingerprint

        run_a = build_dataset(days=5, seed=42)
        run_b = build_dataset(config=SimulatorConfig(days=5, seed=42, seed_strategy="sequential"))
        other = build_dataset(days=5, seed=99)

        self.assertEqual(run_a, run_b)
        self.assertEqual(dataset_fingerprint(run_a), dataset_fingerprint(run_b))
        self.assertNotEqual(dataset_fingerprint(run_a), dataset_fingerprint(other))
        self.assertTrue(set(e["event_id"] for e in run_a).isdisjoint(e["event_id"] for e in other))

    def test_derive_stream_seed_and_validation(self):
        from simulator.activity_simulator import SimulatorConfig, create_rng, derive_stream_seed

        self.assertEqual(
            derive_stream_seed(42, "2026-12-14T09:00:00Z", "DEV-01"),
            derive_stream_seed(42, "2026-12-14T09:00:00Z", "DEV-01"),
        )
        self.assertNotEqual(
            derive_stream_seed(42, "1", "23"),
            derive_stream_seed(42, "12", "3"),
        )
        for edge_seed in (0, -7, 10**18):
            self.assertIsInstance(derive_stream_seed(edge_seed, "day", "DEV-01"), int)

        for bad_seed in (True, False, 3.14, "42"):
            with self.subTest(bad_seed=bad_seed):
                with self.assertRaises(ValueError):
                    create_rng(bad_seed)
                with self.assertRaises(ValueError):
                    SimulatorConfig(seed=bad_seed)
                with self.assertRaises(ValueError):
                    derive_stream_seed(bad_seed, "DEV-01")

        with self.assertRaises(ValueError):
            SimulatorConfig(seed_strategy="unknown")

    def test_partitioned_strategy_is_independent_of_developer_order_and_subset(self):
        from simulator.activity_simulator import SimulatorConfig, build_dataset

        devs = SimulatorConfig().developers
        base = build_dataset(config=SimulatorConfig(days=2, seed=42, seed_strategy="partitioned"))
        reversed_run = build_dataset(
            config=SimulatorConfig(
                days=2,
                seed=42,
                developers=tuple(reversed(devs)),
                seed_strategy="partitioned",
            )
        )
        subset_run = build_dataset(
            config=SimulatorConfig(
                days=2,
                seed=42,
                developers=(devs[0], devs[2]),
                seed_strategy="partitioned",
            )
        )

        for dev in devs:
            dev_id = dev["id"]
            self.assertEqual(
                [e for e in base if e["developer_id"] == dev_id],
                [e for e in reversed_run if e["developer_id"] == dev_id],
            )
        for dev_id in (devs[0]["id"], devs[2]["id"]):
            self.assertEqual(
                [e for e in base if e["developer_id"] == dev_id],
                [e for e in subset_run if e["developer_id"] == dev_id],
            )

    def test_partitioned_strategy_is_independent_of_day_window_and_start_shift(self):
        from simulator.activity_simulator import SimulatorConfig, build_dataset, parse_start_date

        five_days = build_dataset(
            config=SimulatorConfig(
                days=5,
                seed=42,
                start_date=parse_start_date("2026-12-14"),
                seed_strategy="partitioned",
            )
        )
        two_days = build_dataset(
            config=SimulatorConfig(
                days=2,
                seed=42,
                start_date=parse_start_date("2026-12-14"),
                seed_strategy="partitioned",
            )
        )
        day_two_only = build_dataset(
            config=SimulatorConfig(
                days=1,
                seed=42,
                start_date=parse_start_date("2026-12-15"),
                seed_strategy="partitioned",
            )
        )

        self.assertEqual(
            [e for e in five_days if e["timestamp"][:10] in {"2026-12-14", "2026-12-15"}],
            two_days,
        )
        self.assertEqual(
            [e for e in five_days if e["timestamp"].startswith("2026-12-15T")],
            day_two_only,
        )

    def test_simulate_developer_day_deterministic_with_create_rng(self):
        from simulator.activity_simulator import SimulatorConfig, create_rng, simulate_developer_day

        cfg = SimulatorConfig(days=1, seed=123)
        dev = cfg.developers[0]
        run_a = simulate_developer_day(dev, cfg.start_date, create_rng(123), config=cfg)
        run_b = simulate_developer_day(dev, cfg.start_date, create_rng(123), config=cfg)
        run_c = simulate_developer_day(dev, cfg.start_date, create_rng(124), config=cfg)

        self.assertEqual(run_a, run_b)
        self.assertNotEqual(run_a, run_c)

    def test_cli_seed_strategy_fingerprint_and_error_handling(self):
        import json
        import subprocess
        import tempfile
        from simulator.activity_simulator import build_dataset, dataset_fingerprint

        repo_root = Path(__file__).resolve().parents[2]
        script = str(repo_root / "simulator" / "activity_simulator.py")

        with tempfile.TemporaryDirectory() as tmpdir:
            seq_out = Path(tmpdir) / "seq.json"
            seq_res = subprocess.run(
                [
                    sys.executable, script,
                    "--days", "5", "--seed", "42",
                    "--seed-strategy", "sequential",
                    "--show-fingerprint", "--output", str(seq_out),
                ],
                cwd=str(repo_root),
                capture_output=True,
                text=True,
            )
            self.assertEqual(seq_res.returncode, 0, seq_res.stderr)
            expected_seq_fp = dataset_fingerprint(build_dataset(days=5, seed=42))
            self.assertIn(f"Fingerprint (sha256): {expected_seq_fp}", seq_res.stdout)
            self.assertTrue(validate_file(str(seq_out), strict_pr_balance=True, strict_event_types=True))

            part_out = Path(tmpdir) / "part.json"
            part_res = subprocess.run(
                [
                    sys.executable, script,
                    "--days", "2", "--seed", "17",
                    "--seed-strategy", "partitioned",
                    "--show-fingerprint", "--output", str(part_out),
                ],
                cwd=str(repo_root),
                capture_output=True,
                text=True,
            )
            self.assertEqual(part_res.returncode, 0, part_res.stderr)
            expected_part_events = build_dataset(days=2, seed=17, seed_strategy="partitioned")
            expected_part_fp = dataset_fingerprint(expected_part_events)
            self.assertIn(f"Fingerprint (sha256): {expected_part_fp}", part_res.stdout)
            self.assertEqual(json.loads(part_out.read_text(encoding="utf-8")), expected_part_events)

            bad_strat = subprocess.run(
                [sys.executable, script, "--seed-strategy", "bogus"],
                cwd=str(repo_root),
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(bad_strat.returncode, 0)

            bad_days = subprocess.run(
                [sys.executable, script, "--days", "0"],
                cwd=str(repo_root),
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(bad_days.returncode, 0)
            self.assertNotIn("Traceback", bad_days.stderr)


if __name__ == "__main__":
    unittest.main()


class TestContextSwitchTypeValidation(unittest.TestCase):
    def _make_jira_event(self, event_type, switched, switch_type=None, include_key=False):
        import copy

        sample = build_dataset(days=14, seed=9)
        base = next(e for e in sample if e.get("event_type") == event_type)
        event = copy.deepcopy(base)
        event["event_id"] = f"evt-ctx-{event_type}"
        event["metadata"].pop("paired_event_id", None)
        event["metadata"]["context_switched"] = switched
        if include_key:
            event["metadata"]["context_switch_type"] = switch_type
        else:
            event["metadata"].pop("context_switch_type", None)
        return event

    def test_valid_planned_and_unplanned_context_switch_types(self):
        planned = self._make_jira_event("issue_status_update", True, "planned", True)
        unplanned = self._make_jira_event("issue_blocker_flagged", True, "unplanned", True)
        unplanned["timestamp"] = planned["timestamp"]
        errors, _ = validate_events([planned, unplanned])
        self.assertEqual(errors, [])

    def test_missing_or_invalid_context_switch_type_fails(self):
        missing = self._make_jira_event("issue_status_update", True, include_key=False)
        errors, _ = validate_events([missing])
        self.assertTrue(any("missing/invalid metadata.context_switch_type" in e for e in errors))

        invalid = self._make_jira_event("issue_blocker_flagged", True, "adhoc", True)
        errors, _ = validate_events([invalid])
        self.assertTrue(any("missing/invalid metadata.context_switch_type" in e for e in errors))

    def test_unexpected_context_switch_type_when_not_switched_fails(self):
        event = self._make_jira_event("issue_status_update", False, "planned", True)
        errors, _ = validate_events([event])
        self.assertTrue(any("unexpected metadata.context_switch_type" in e for e in errors))
