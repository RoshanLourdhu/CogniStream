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
