import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.agents import org_improvement_guardian_agent as guardian


class DailyReviewLedgerLifecycleTests(unittest.TestCase):
    def test_active_control_closes_without_hiding_missing_control(self):
        self.assertEqual(
            guardian.desired_classification_state(
                {"class": "observe", "action": "fund_post_mortem_controls_active"}, 1077
            ),
            "closed",
        )
        self.assertEqual(
            guardian.desired_classification_state(
                {"class": "patch_proposal", "action": "fund_post_mortem_pattern_controls"}, 1077
            ),
            "proposed",
        )

    def test_running_trial_survives_observation_circuit_breaker(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            ledger = Path(temp_dir) / "ledger.json"
            latest = Path(temp_dir) / "latest.json"
            finding = {
                "area": "test",
                "finding_key": "running",
                "class": "observe",
                "action": "watch",
            }
            item_id = guardian.improvement_id("guardian_classification", "running")
            ledger.write_text(
                json.dumps(
                    {
                        "items": [
                            {
                                "id": item_id,
                                "state": "running",
                                "source": "guardian_classification",
                                "repeat_count": guardian.REPEAT_CIRCUIT_BREAKER_REVIEWS + 100,
                                "evidence_fingerprint": guardian.semantic_fingerprint(finding),
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            with (
                patch.object(guardian, "IMPROVEMENT_LEDGER", ledger),
                patch.object(guardian, "IMPROVEMENT_LATEST", latest),
                patch.object(guardian, "write_json_and_static", lambda path, payload: None),
            ):
                packet = guardian.merge_improvement_ledger(
                    [finding], [], "2026-08-07T00:00:00+00:00"
                )
            row = next(item for item in packet["items"] if item["id"] == item_id)
            self.assertEqual(row["state"], "running")
            self.assertNotIn("resolution", row)


if __name__ == "__main__":
    unittest.main()
