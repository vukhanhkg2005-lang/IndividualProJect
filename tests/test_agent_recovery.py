import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.routes import Routes
from src.server import ROOT
from src.trips import Problem, Trips


class ApprovalRecoveryTest(unittest.TestCase):
    def setUp(self):
        (ROOT / ".local").mkdir(exist_ok=True)

    def test_recovers_after_checkpoint_resume_without_double_committing(self):
        with tempfile.TemporaryDirectory(dir=ROOT / ".local") as folder:
            path = Path(folder) / "trip.sqlite3"
            service = Trips(path, Routes())
            trip = service.create("owner", {"soc": 58, "weather": "dry"})
            pending = service.change("owner", trip["id"], "event", {"revision": 1, "kind": "full"})
            before = service.approval_snapshot(trip["id"])
            self.assertTrue(before.tasks[0].interrupts)
            resume = service.agent.resume

            def interrupted_process(*args):
                resume(*args)
                raise OSError("simulated shutdown after the checkpoint commit")

            with patch.object(service.agent, "resume", side_effect=interrupted_process), self.assertRaises(OSError):
                service.change("owner", trip["id"], "decision", {"revision": 2, "accept": True})

            restarted = Trips(path, Routes())
            with self.assertRaises(Problem) as foreign:
                restarted.get("different-owner", trip["id"])
            self.assertEqual(foreign.exception.status, 404)
            with self.assertLogs("ev", "INFO") as trace:
                result = restarted.get("owner", trip["id"])
            self.assertTrue(any('"approval":"recovered"' in line for line in trace.output))
            self.assertTrue(all(trip["id"] not in line for line in trace.output))
            self.assertEqual(result["revision"], 3)
            self.assertEqual(result["active"], pending["proposal"])
            self.assertEqual(restarted.get("owner", trip["id"]), result)

    def test_recreates_missing_graph_after_restoring_trip_store(self):
        with tempfile.TemporaryDirectory(dir=ROOT / ".local") as folder:
            path = Path(folder) / "trip.sqlite3"
            service = Trips(path, Routes())
            trip = service.create("owner", {"soc": 58, "weather": "dry"})
            service.change("owner", trip["id"], "event", {"revision": 1, "kind": "full"})
            path.with_suffix(".graph.sqlite3").unlink()
            restored = Trips(path, Routes())
            stopped = restored.change("owner", trip["id"], "decision", {"revision": 2, "accept": False})
            self.assertEqual(stopped["state"], "blocked")
            self.assertEqual(restored.approval_snapshot(trip["id"]).values["user_approval_status"], "rejected")
