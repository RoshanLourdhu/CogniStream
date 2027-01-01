import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from fastapi.testclient import TestClient
from simulator.mock_api import SOURCE_ALIASES, app
from simulator.schema import VALID_SOURCES
from simulator.validate_data import validate_events


class TestMockAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_health_check(self):
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(
            res.json(),
            {"status": "ok", "service": "cognistream-activity-simulator"},
        )

    def test_get_events_deterministic_and_valid(self):
        res_a = self.client.get("/events?days=1&seed=77")
        res_b = self.client.get("/events?days=1&seed=77")
        self.assertEqual(res_a.status_code, 200)
        self.assertEqual(res_b.status_code, 200)

        body_a = res_a.json()
        body_b = res_b.json()
        self.assertEqual(body_a["count"], len(body_a["events"]))
        self.assertGreater(body_a["count"], 0)
        self.assertEqual(body_a["events"], body_b["events"])

        errors, summary = validate_events(body_a["events"])
        self.assertEqual(errors, [])
        self.assertEqual(summary["unique_event_ids"], body_a["count"])

    def test_get_events_source_filter_and_bounds(self):
        res = self.client.get("/events?days=1&seed=77&source=github")
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(set(body), {"count", "events"})
        self.assertEqual(body["count"], len(body["events"]))
        self.assertGreater(body["count"], 0)
        self.assertTrue(all(e["source"] == "github" for e in body["events"]))

        vscode_res = self.client.get("/events?days=1&seed=77&source=%20VSCoDe%20")
        self.assertEqual(vscode_res.status_code, 200)
        vscode_body = vscode_res.json()
        self.assertEqual(vscode_body["count"], len(vscode_body["events"]))
        self.assertGreater(vscode_body["count"], 0)
        self.assertTrue(
            all(e["source"] == SOURCE_ALIASES["vscode"] for e in vscode_body["events"])
        )

        empty_res = self.client.get("/events?days=1&source=")
        self.assertEqual(empty_res.status_code, 400)
        invalid_res = self.client.get("/events?days=1&source=invalid")
        self.assertEqual(invalid_res.status_code, 400)
        expected_detail = (
            f"Invalid source. Must be one of {sorted(VALID_SOURCES)} "
            "(or alias 'vscode')."
        )
        self.assertEqual(empty_res.json()["detail"], expected_detail)
        self.assertEqual(invalid_res.json()["detail"], expected_detail)

        aliases = {
            "vscode": "vscode_activitywatch",
            "vscode_activitywatch": "vscode_activitywatch",
            "github": "github",
            "slack": "slack",
            "jira": "jira",
        }
        self.assertEqual(SOURCE_ALIASES, aliases)
        self.assertEqual(self.client.get("/events?days=0").status_code, 422)
        self.assertEqual(self.client.get("/events?days=31").status_code, 422)

    def test_get_events_by_source_alias_and_404(self):
        res = self.client.get("/events/vscode?days=1&seed=77")
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["source"], "vscode_activitywatch")
        self.assertEqual(body["count"], len(body["events"]))
        self.assertGreater(body["count"], 0)
        self.assertTrue(all(e["source"] == "vscode_activitywatch" for e in body["events"]))

        self.assertEqual(self.client.get("/events/unknown_source?days=1").status_code, 404)

    def test_get_events_does_not_write_data_files(self):
        data_dir = ROOT_DIR / "simulator" / "data"
        before = (
            {p.name: p.stat().st_mtime_ns for p in data_dir.glob("*")}
            if data_dir.exists()
            else {}
        )
        res = self.client.get("/events?days=1&seed=42")
        self.assertEqual(res.status_code, 200)
        after = (
            {p.name: p.stat().st_mtime_ns for p in data_dir.glob("*")}
            if data_dir.exists()
            else {}
        )
        self.assertEqual(before, after)

class TestMockAPISeedReproducibility(unittest.TestCase):
    def test_events_seed_and_seed_strategy_reproducibility(self):
        client = TestClient(app)
        a = client.get("/events?days=2&seed=77&seed_strategy=partitioned")
        b = client.get("/events?days=2&seed=77&seed_strategy=PARTITIONED")
        c = client.get("/events?days=2&seed=78&seed_strategy=partitioned")
        d = client.get("/events/vscode?days=2&seed=77&seed_strategy=partitioned")

        self.assertEqual(a.status_code, 200)
        self.assertEqual(b.status_code, 200)
        self.assertEqual(c.status_code, 200)
        self.assertEqual(d.status_code, 200)
        self.assertEqual(a.json(), b.json())
        self.assertNotEqual(a.json()["events"], c.json()["events"])
        self.assertEqual(d.json()["source"], "vscode_activitywatch")
        self.assertEqual(
            d.json()["events"],
            [e for e in a.json()["events"] if e["source"] == "vscode_activitywatch"],
        )

    def test_events_invalid_seed_strategy_and_non_int_seed_rejected(self):
        client = TestClient(app)
        self.assertEqual(client.get("/events?days=1&seed=42&seed_strategy=invalid").status_code, 400)
        self.assertEqual(client.get("/events/github?days=1&seed=42&seed_strategy=invalid").status_code, 400)
        self.assertEqual(client.get("/events?days=1&seed=abc").status_code, 422)


if __name__ == "__main__":
    unittest.main()
