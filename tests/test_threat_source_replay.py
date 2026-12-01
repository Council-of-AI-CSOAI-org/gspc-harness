"""Synthetic negative controls; not a live cloud or payment attack."""
import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import threat_source_replay as ts


def kev(cves, version, release):
    v = [
        {"cveID": c, "vendorProject": "Synthetic", "dateAdded": "2026-11-30",
         "requiredAction": "Remediate", "dueDate": "2026-12-10"}
        for c in cves
    ]
    return {
        "catalogVersion": version, "dateReleased": release,
        "count": len(v), "vulnerabilities": v,
    }


def fixture_objects():
    old = kev(("CVE-2026-1000", "CVE-2026-1001"), "x1", "2026-10-01T00:00:00Z")
    new = kev(("CVE-2026-1001", "CVE-2026-1002"), "x2", "2026-11-01T00:00:00Z")
    new["vulnerabilities"][0]["requiredAction"] = "Update policy"
    index = {
        "schema": "csoai.measurement-capsule-index/0.3", "as_of": "2026-11-29T00:00:00Z",
        "date": "2026-11-29", "batches": [{"n_capsules": 3, "signature_state": "VERIFIES"},
                                         {"n_capsules": 2, "signature_state": "PENDING"}],
        "n_capsules_total": 5,
        "authority_state": (
            "NONE: measurement only; this capsule grants and records no execution authority"),
        "freshness": {"adapters": {"a": {"state": "NOT_UPDATED"},
                                   "b": {"state": "CARRIED"}},
                       "not_updated": ["a@2026-10-25"]},
        "pending_source": [{"adapter": "a", "why": "NOT_UPDATED"}],
        "prev_date": "2026-11-28", "gap_days": 0, "index_root": "f" * 64,
    }
    x402 = {
        "schema": "csoai.reach-list/0.1", "n": 3, "type": "x402",
        "newest_observation": "2026-09-06T00:00:00Z",
        "columns": ["key", "observed", "paid_observations"],
        "rows": [["a", "DELIVERED", 1], ["b", "REFUSED", 1], ["c", "UNMEASURED", None]],
    }
    external = {
        "kind": "csoai.public-external-evidence/0.1",
        "qualification": "OWNER_REVIEWED_SOURCE_ONLY",
        "not_regulatory_endorsement": True, "unknown_is_not_zero": True,
        "reviewed_at": "2026-11-30", "records": [{"event": "synthetic"}],
    }
    return {
        "cisa_before": old, "cisa_after": new, "capsule_index": index,
        "x402_catalogue": x402, "external_use": external
    }


def fixture_bytes():
    return {k: ts.canonical(v) for k, v in fixture_objects().items()}


class SourceTests(unittest.TestCase):
    def test_add_remove_modify_and_reconcile(self):
        d = ts.cisa_diff(fixture_objects()["cisa_before"], fixture_objects()["cisa_after"])
        self.assertEqual([d["added_n"], d["removed_n"], d["modified_existing_n"]], [1, 1, 1])
        self.assertEqual(d["modified_field_counts"]["requiredAction"], 1)

    def test_count_mismatch_is_rejected(self):
        o = fixture_objects()["cisa_after"]
        o["count"] = 999
        with self.assertRaisesRegex(ts.MeasureError, "count mismatch"):
            ts.cisa_map(o)

    def test_duplicate_cve_is_rejected(self):
        o = fixture_objects()["cisa_after"]
        o["vulnerabilities"].append(o["vulnerabilities"][0])
        o["count"] += 1
        with self.assertRaisesRegex(ts.MeasureError, "duplicate"):
            ts.cisa_map(o)

    def test_wrong_ordered_versions_rejected(self):
        o = fixture_objects()
        with self.assertRaisesRegex(ts.MeasureError, "chronological"):
            ts.cisa_diff(o["cisa_after"], o["cisa_before"])

    def test_missing_source_rejected(self):
        o = fixture_bytes()
        del o["cisa_before"]
        with self.assertRaisesRegex(ts.MeasureError, "missing source"):
            ts.measure(o, "2026-12-01T03:00:00Z")

    def test_forged_json_rejected(self):
        o = fixture_bytes()
        o["x402_catalogue"] = b"html-not-json"
        with self.assertRaisesRegex(ts.MeasureError, "invalid JSON"):
            ts.measure(o, "2026-12-01T03:00:00Z")

    def test_stable_source_field_hash(self):
        self.assertEqual(ts.digest(ts.canonical({"x": 1, "y": 2})),
                         ts.digest(ts.canonical({"y": 2, "x": 1})))


class CapsuleAndX402Tests(unittest.TestCase):
    def test_capsule_n_reconciles(self):
        self.assertEqual(ts.capsule_measure(fixture_objects()["capsule_index"])["capsule_n"], 5)

    def test_count_bypass_rejected(self):
        i = fixture_objects()["capsule_index"]
        i["n_capsules_total"] = 99
        with self.assertRaisesRegex(ts.MeasureError, "does not reconcile"):
            ts.capsule_measure(i)

    def test_false_authority_rejected(self):
        i = fixture_objects()["capsule_index"]
        i["authority_state"] = "PERMISSION_GRANTED"
        with self.assertRaisesRegex(ts.MeasureError, "authority"):
            ts.capsule_measure(i)

    def test_unknown_freshness_rejected(self):
        i = fixture_objects()["capsule_index"]
        del i["freshness"]
        with self.assertRaisesRegex(ts.MeasureError, "freshness"):
            ts.capsule_measure(i)

    def test_x402_denominator(self):
        c = ts.x402_measure(fixture_objects()["x402_catalogue"])
        self.assertEqual(c["observed_statuses"]["DELIVERED"], 1)
        self.assertEqual(c["payment_status"], "NO_PAYMENT_OR_DELIVERY_RECEIPT_VERIFIED")

    def test_false_x402_catalogue_total_rejected(self):
        o = fixture_objects()["x402_catalogue"]
        o["n"] = 99
        with self.assertRaisesRegex(ts.MeasureError, "count mismatch"):
            ts.x402_measure(o)

    def test_duplicate_door_rejected(self):
        o = fixture_objects()["x402_catalogue"]
        o["rows"][1][0] = "a"
        with self.assertRaisesRegex(ts.MeasureError, "duplicate"):
            ts.x402_measure(o)

    def test_external_claim_not_endorsement(self):
        o = fixture_objects()["external_use"]
        o["not_regulatory_endorsement"] = False
        with self.assertRaisesRegex(ts.MeasureError, "endorsement"):
            ts.external_use_measure(o)


class ReceiptTests(unittest.TestCase):
    def create(self):
        return ts.measure(fixture_bytes(), "2026-12-01T03:00:00Z")

    def test_integrity_valid(self):
        self.assertTrue(ts.verify(self.create()))

    def test_byte_determinism_at_same_sources_and_time(self):
        self.assertEqual(self.create(), self.create())

    def test_tampered_source_claim_rejected(self):
        p = self.create()
        p["measurement"]["cisa_source_drift"]["added_n"] = 777
        self.assertFalse(ts.verify(p))

    def test_false_paid_acceptance_rejected_even_rehashed(self):
        p = self.create()
        p["measurement"]["x402_payment"] = "SETTLED"
        p["measurement_sha256"] = ts.digest(ts.canonical(p["measurement"]))
        with self.assertRaisesRegex(ts.MeasureError, "payment"):
            ts.verify(p)

    def test_false_signing_rejected_even_rehashed(self):
        p = self.create()
        p["measurement"]["capsule_signature"] = "VERIFIED"
        p["measurement_sha256"] = ts.digest(ts.canonical(p["measurement"]))
        with self.assertRaisesRegex(ts.MeasureError, "signature"):
            ts.verify(p)

    def test_false_acceptance_rejected_even_rehashed(self):
        p = self.create()
        p["measurement"]["recipient_acknowledgement"] = "ACCEPTED"
        p["measurement_sha256"] = ts.digest(ts.canonical(p["measurement"]))
        with self.assertRaisesRegex(ts.MeasureError, "acceptance"):
            ts.verify(p)

    def test_no_gspc_certification(self):
        x = self.create()["measurement"]["candidate_gspc_measure"]
        self.assertEqual(x["admission"], "SCOPED_SOURCE_MEASUREMENT; NOT_AN_AXIS_CERTIFICATION")
        self.assertEqual(x["cryptographic_signature_verification"], "NOT_RUN")
        self.assertEqual(x["paid_service_acceptance"], "UNMEASURED")

    def test_not_a_cloud_attack_run(self):
        self.assertIn("No vulnerability was exploited", self.create()["measurement"]["interpretation"])


if __name__ == "__main__":
    unittest.main()
