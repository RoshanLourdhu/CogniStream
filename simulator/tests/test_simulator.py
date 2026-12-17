import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from schema import ActivityEvent
from activity_simulator import generate_dataset
from simulator.activity_simulator import build_dataset
from validate_data import validate_file


class TestCogniStreamSimulator(unittest.TestCase):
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
        batch = generate_dataset(days=2, seed=99, output_path=test_out)
        self.assertGreater(len(batch), 0)
        self.assertTrue(validate_file(test_out))


if __name__ == "__main__":
    unittest.main()
