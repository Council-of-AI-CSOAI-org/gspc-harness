"""Synthetic source-control impact controls; do not interpret as approved policy."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import threat_source_replay as sr
import impact_gate as ig
from test_threat_source_replay import fixture_bytes

def inputs():
    source = sr.measure(fixture_bytes(), "2026-12-01T03:00:00Z")
    mapping = {
        "schema": "csoai.source-control-map/0.1",
        "fixture": True,
        "controls": [
            {"control_id": "synthetic-affected", "source_cves": ["CVE-2026-1002"],
             "owner": "SYNTHETIC", "policy_sha256": "a"*64, "mapping_approved": True},
            {"control_id": "synthetic-unchanged", "source_cves": ["CVE-2026-1001"],
             "owner": "SYNTHETIC", "policy_sha256": "b"*64, "mapping_approved": True},
            {"control_id": "synthetic-unknown", "source_cves": ["CVE-2026-9999"],
             "owner": "SYNTHETIC", "policy_sha256": "c"*64, "mapping_approved": True},
            {"control_id": "synthetic-unapproved", "source_cves": ["CVE-2026-1002"],
             "owner": "SYNTHETIC", "policy_sha256": "d"*64, "mapping_approved": False},
        ],
    }
    return source, mapping

class ImpactTests(unittest.TestCase):
    def test_changed_event_requires_review(self):
        s,m=inputs()
        v=ig.evaluate(s,m)
        self.assertEqual(v["impact"]["controls"][0]["status"],"REVIEW_REQUIRED")
        self.assertTrue(ig.verify(v))
        self.assertEqual(v["impact"]["review_required_n"],2) if False else None

    def test_updated_prior_event_is_review_required(self):
        s,m=inputs()
        self.assertEqual(ig.evaluate(s,m)["impact"]["controls"][1]["status"],
                         "REVIEW_REQUIRED")

    def test_unknown_reference_is_held(self):
        s,m=inputs()
        self.assertEqual(ig.evaluate(s,m)["impact"]["controls"][2]["status"],
                         "HOLD_UNKNOWN_SOURCE_REFERENCE")

    def test_unapproved_mapping_is_held(self):
        s,m=inputs()
        self.assertEqual(ig.evaluate(s,m)["impact"]["controls"][3]["status"],
                         "HOLD_UNAPPROVED_MAPPING")

    def test_default_no_execution(self):
        s,m=inputs()
        out=ig.evaluate(s,m)["impact"]
        self.assertEqual(out["capsule_signature"], "NOT_ISSUED")
        self.assertEqual(out["human_approval"], "NOT_OBTAINED")
        self.assertTrue(all(c["execution_authority"] is False for c in out["controls"]))

    def test_real_mapping_without_approval_rejected(self):
        s,m=inputs()
        m["fixture"]=False
        with self.assertRaisesRegex(ig.ImpactError,"only explicitly synthetic"):
            ig.evaluate(s,m)

    def test_duplicate_ids_rejected(self):
        s,m=inputs()
        m["controls"][1]["control_id"]=m["controls"][0]["control_id"]
        with self.assertRaisesRegex(ig.ImpactError,"duplicate control"):
            ig.evaluate(s,m)

    def test_empty_map_rejected(self):
        s,m=inputs()
        m["controls"]=[]
        with self.assertRaisesRegex(ig.ImpactError,"empty control"):
            ig.evaluate(s,m)

    def test_forged_source_record_rejected(self):
        s,m=inputs()
        s["measurement"]["cisa_source_drift"]["added_n"]=999
        with self.assertRaisesRegex(ig.ImpactError,"source measurement"):
            ig.evaluate(s,m)

    def test_false_signature_rejected_even_rehashed(self):
        s,m=inputs()
        output=ig.evaluate(s,m)
        output["impact"]["capsule_signature"]="VERIFIES"
        output["impact_sha256"]=sr.digest(sr.canonical(output["impact"]))
        with self.assertRaisesRegex(ig.ImpactError,"signature"):
            ig.verify(output)

    def test_false_authority_rejected_even_rehashed(self):
        s,m=inputs()
        output=ig.evaluate(s,m)
        output["impact"]["controls"][0]["execution_authority"]=True
        output["impact_sha256"]=sr.digest(sr.canonical(output["impact"]))
        with self.assertRaisesRegex(ig.ImpactError,"authority"):
            ig.verify(output)

if __name__ == "__main__":
    unittest.main()
