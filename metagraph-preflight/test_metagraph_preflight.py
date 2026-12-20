import json
import unittest
from pathlib import Path

from metagraph_preflight import analyze, compare, normalize

HERE = Path(__file__).parent


class MetagraphPreflightTests(unittest.TestCase):
    def test_sample_detects_explainable_signals(self):
        payload = json.loads((HERE / "sample-metagraph.json").read_text())
        report = analyze(normalize(payload), current_block=1_000_000)
        codes = {finding["code"] for finding in report["findings"]}
        self.assertIn("STAKE_CONCENTRATION", codes)
        self.assertIn("SHARED_COLDKEYS", codes)
        self.assertIn("SHARED_ENDPOINTS", codes)
        self.assertIn("STALE_NEURONS", codes)
        self.assertLess(report["health_score"], 100)

    def test_columnar_export_is_normalized(self):
        rows = normalize(
            {
                "uids": [0, 1],
                "stake": [10, 5],
                "incentive": [0.7, 0.3],
                "validator_permit": [True, False],
            }
        )
        self.assertEqual([row["uid"] for row in rows], [0, 1])
        self.assertEqual(rows[0]["stake"], 10)

    def test_incentive_concentration_finding(self):
        rows = normalize(
            {
                "neurons": [
                    {"uid": uid, "stake": 1, "incentive": 100 if uid == 0 else 0}
                    for uid in range(20)
                ]
            }
        )
        report = analyze(rows)
        codes = {finding["code"] for finding in report["findings"]}
        self.assertIn("INCENTIVE_CONCENTRATION", codes)

    def test_snapshot_drift(self):
        before = normalize(
            json.loads((HERE / "sample-metagraph-previous.json").read_text())
        )
        after = normalize(json.loads((HERE / "sample-metagraph.json").read_text()))
        drift = compare(before, after)
        self.assertEqual(drift["uids_added"], [9])
        self.assertEqual(drift["common_uids"], 9)


if __name__ == "__main__":
    unittest.main()
