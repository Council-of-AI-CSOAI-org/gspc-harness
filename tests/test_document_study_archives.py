"""Frozen report and current 34-axis source crosswalk have explicit honesty gates."""
import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import run_document_corruption_study as study
import axis_scope_receipt as axes
import assurance_chain_readiness as old_chain
import document_lineage_gate as lineage

ARTIFACTS = ROOT / "evidence" / "single-file-charter-20261201"


class SourcePinnedResearchTests(unittest.TestCase):
    def test_saved_experiment_regenerates_exact_report(self):
        generated, assets = study.run()
        current = json.loads((ARTIFACTS / "experiment_report.json").read_text())
        self.assertEqual(generated, current)
        for path, expected_bytes in assets.items():
            self.assertEqual((ARTIFACTS / path).read_bytes(), expected_bytes)
            self.assertEqual(hashlib.sha256(expected_bytes).hexdigest(),
                             current["asset_sha256"][path])

    def test_frozen_report_refuses_unsupported_root_and_human_claims(self):
        current = json.loads((ARTIFACTS / "experiment_report.json").read_text())
        self.assertEqual(current["root_ceremony"], "NOT_RUN")
        self.assertEqual(current["real_human_approval"], "NOT_OBTAINED")
        self.assertEqual(current["real_agent_action_stopped"], "NOT_OBSERVED")
        self.assertEqual(current["paid_x402_delivery"], "NOT_ATTEMPTED")
        self.assertEqual(current["production_regulatory_compliance"], "NOT_ESTABLISHED")

    def test_live_34_axis_snapshot_is_pinned_and_scoped(self):
        report = axes.read(ARTIFACTS / "public_gspc_34_axis_snapshot.json",
                           ARTIFACTS / "axis_acquisition.json")
        self.assertEqual(report["axes_total"], 34)
        self.assertEqual(report["candidate_axes"], 18)
        self.assertEqual(report["axes_newly_measured"], 0)
        self.assertEqual(report["out_of_scope_axes"], 16)
        self.assertTrue(all(not x["public_quote_authorised"] for x in report["axes"]))
        self.assertTrue(all(x["new_experiment_n"] == 0 for x in report["axes"]))
        self.assertEqual(
            report,
            json.loads((ARTIFACTS / "axis_scope_receipt.json").read_text()))

    def test_corrupted_axis_snapshot_fails_pinned_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source.json"
            acquisition = Path(tmp) / "acquisition.json"
            raw = (ARTIFACTS / "public_gspc_34_axis_snapshot.json").read_bytes()
            raw = raw.replace(b'governance', b'gov3rnance', 1)
            source.write_bytes(raw)
            acquisition.write_bytes((ARTIFACTS/"axis_acquisition.json").read_bytes())
            with self.assertRaisesRegex(axes.AxisError, "unpinned"):
                axes.read(source, acquisition)

    def test_all_34_covered_does_not_mean_all_34_rerun(self):
        result = axes.read(ARTIFACTS / "public_gspc_34_axis_snapshot.json",
                           ARTIFACTS / "axis_acquisition.json")
        self.assertEqual(result["axes_newly_measured"], 0)
        self.assertEqual(len([x for x in result["axes"]
                              if x["new_experiment_state"].startswith("CANDIDATE")]),18)

    def test_prior_cisa_x402_stack_is_still_not_production_ready(self):
        current = old_chain.from_archives(ROOT)
        self.assertTrue(old_chain.verify(current))
        self.assertEqual(current["readiness"]["status"], "HOLD_REQUIRED_ADVANCED_GATES")
        self.assertFalse(current["readiness"]["production_ready"])
        result = json.loads((ARTIFACTS / "experiment_report.json").read_text())
        self.assertEqual(result["operational_status"], "HOLD_REAL_HUMAN_AND_ISSUER")
        # The conjunction of two different holds cannot produce a root certificate.
        self.assertEqual(current["readiness"]["stages"]["existing_capsule_issuer"],
                         "NOT_ISSUED")


if __name__ == "__main__":
    unittest.main()
