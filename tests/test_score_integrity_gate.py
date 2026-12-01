"""Regression: saved actual Inspect mock run must be held until scores reconcile."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import score_integrity_gate as gate


class ScoreEvidenceGateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = ROOT / "evidence" / "gspc-missingness-20261201"

    def test_earlier_report_fails_even_though_run_success(self):
        r = gate.assess(self.dir / "before.eval")
        self.assertEqual(r["execution_status"], "success")
        self.assertEqual(r["status"], "HOLD")
        self.assertEqual(r["checks"][0]["status"], "HOLD_MISMATCH")
        self.assertEqual(r["checks"][0]["raw_unmeasured"], 24)
        self.assertEqual(r["checks"][0]["reported_measured"], 24.0)
        self.assertFalse(r["eligible_for_capsule_issuance"])
        self.assertFalse(r["eligible_for_x402_paid_evidence"])

    def test_corrected_report_passes_parity_without_granting_authority(self):
        r = gate.assess(self.dir / "after.eval")
        self.assertEqual(r["status"], "PASS_SOURCE_SCORE_PARITY")
        self.assertEqual(r["checks"][0]["raw_measured"], 0)
        self.assertEqual(r["checks"][0]["reported_unmeasured"], 24.0)
        self.assertTrue(r["checks"][0]["reconciles"]["counts"])
        self.assertFalse(r["eligible_for_capsule_issuance"])
        self.assertFalse(r["eligible_for_public_score"])
        self.assertEqual(r["capsule_signature"], "NOT_ISSUED")
        self.assertEqual(r["x402_payment"], "NOT_ATTEMPTED")
        self.assertEqual(r["independent_receiver"], "NOT_RUN")


if __name__ == "__main__":
    unittest.main()
