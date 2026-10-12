import argparse
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.agent_task_state import upsert_event


def args(command, state, latest, **overrides):
    values = {
        "command": command, "state": str(state), "latest": str(latest),
        "task_id": "task_x", "owner": "worker", "kind": "test",
        "scope": "verify compact pipeline", "files": "", "checks": "",
        "summary": "started compact pipeline verification", "detail": "",
        "returncode": None, "expected_metric": "required_failures",
        "expected_relation": "required_failures equals zero",
        "falsifier": "any required stage reports failure", "evidence_refs": "artifact:before",
        "guide_ref": "guide:one", "working_ref": "working:one", "comparison": "",
    }
    values.update(overrides)
    return argparse.Namespace(**values)


class TaskContinuityTests(unittest.TestCase):
    def test_prediction_is_recorded_before_later_comparison(self):
        with tempfile.TemporaryDirectory() as directory, patch("scripts.agent_task_state.write_latest"):
            state = Path(directory) / "tasks.json"
            latest = Path(directory) / "latest.json"
            upsert_event(args("start", state, latest))
            snapshot = upsert_event(args("complete", state, latest, summary="required failures were zero", comparison="matched", evidence_refs="artifact:after", returncode=0))
            data = __import__("json").loads(state.read_text())
        contract = data["tasks"]["task_x"]["continuity"]
        self.assertEqual(contract["comparison"]["result"], "matched")
        self.assertEqual(len(contract["observations"]), 1)
        self.assertEqual(contract["checkpoint"]["authority_delta"], "none")

    def test_legacy_caller_remains_readable(self):
        with tempfile.TemporaryDirectory() as directory, patch("scripts.agent_task_state.write_latest"):
            state = Path(directory) / "tasks.json"
            latest = Path(directory) / "latest.json"
            upsert_event(args("start", state, latest, expected_metric="", expected_relation="", falsifier=""))
            data = __import__("json").loads(state.read_text())
        self.assertEqual(data["tasks"]["task_x"]["continuity"]["comparison"]["result"], "legacy_uninstrumented")

    def test_partial_prediction_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory, patch("scripts.agent_task_state.write_latest"):
            with self.assertRaises(ValueError):
                upsert_event(args("start", Path(directory) / "tasks.json", Path(directory) / "latest.json", falsifier=""))

    def test_prediction_without_original_evidence_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory, patch("scripts.agent_task_state.write_latest"):
            with self.assertRaises(ValueError):
                upsert_event(args("start", Path(directory) / "tasks.json", Path(directory) / "latest.json", evidence_refs=""))


if __name__ == "__main__":
    unittest.main()
