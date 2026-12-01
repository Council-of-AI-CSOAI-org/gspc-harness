"""Formal Croissant 1.1 metadata validation AND actual Synthea byte integrity.

Note: Croissant metadata validation does not itself prove that downloaded source
bytes match a saved SHA-256. The Council source gate tests that separately.
"""
import copy
import gzip
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

import mlcroissant as mlc

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "evidence" / "synthea-croissant-20261201"
sys.path.insert(0, str(ROOT / "tools"))
import synthea_croissant_integrity as research
import document_lineage_gate as lineage


class SyntheaCroissantTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw, cls.descriptor, cls.provenance = research.load(DIR)

    def test_official_source_member_sha_matches_archive_and_claim(self):
        self.assertEqual(len(self.raw), 579074)
        self.assertEqual(hashlib.sha256(self.raw).hexdigest(), research.KNOWN_SHA)
        self.assertEqual(len(research.csv_rows(self.raw)), 4017)

    def test_original_source_metadata_validates_with_official_mlcroissant(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "conditions.csv").write_bytes(self.raw)
            (p / "metadata.json").write_text(json.dumps(self.descriptor))
            ds = mlc.Dataset(str(p / "metadata.json"))
            self.assertEqual(ds.metadata.to_json()["conformsTo"],
                             "http://mlcommons.org/croissant/1.1")

    def test_single_real_synthea_record_cell_changes_one_byte(self):
        changed = research.one_code_change(self.raw)
        self.assertEqual(len(changed), len(self.raw))
        self.assertEqual(sum(x != y for x, y in zip(self.raw, changed)), 1)
        old_rows = research.csv_rows(self.raw)
        new_rows = research.csv_rows(changed)
        self.assertEqual(len(old_rows), len(new_rows))
        self.assertEqual(old_rows[0]["CODE"], "224295006")
        self.assertEqual(new_rows[0]["CODE"], "224295007")
        self.assertEqual(old_rows[1:], new_rows[1:])

    def test_croissant_parser_does_not_establish_content_hash_integrity(self):
        # Changed file remains readable and the *unchanged* metadata remains
        # syntactically valid; source-byte comparison must be a separate gate.
        altered = research.one_code_change(self.raw)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "conditions.csv").write_bytes(altered)
            (p / "metadata.json").write_text(json.dumps(self.descriptor))
            meta = mlc.Dataset(str(p / "metadata.json")).metadata.to_json()
            self.assertEqual(meta["conformsTo"],
                             "http://mlcommons.org/croissant/1.1")
        manifest = lineage.baseline_manifest({"conditions.csv": self.raw})
        trusted = lineage.sha(lineage.canonical(manifest))
        envelope = lineage.impact(manifest, {"conditions.csv": altered},
                                  research.graph(), trusted_manifest_sha256=trusted,
                                  descriptor=self.descriptor)
        self.assertEqual(envelope["observation"]["changed_file_n"], 1)
        self.assertEqual(envelope["observation"]["decision"],
                         "HOLD_AFFECTED_CLAIMS")

    def test_croissant_file_object_matches_pinned_manifest(self):
        manifest = lineage.baseline_manifest({"conditions.csv": self.raw})
        x = lineage.inspect_croissant_subset(self.descriptor, manifest)
        self.assertEqual(x["status"], "PASS_DESCRIPTOR_MANIFEST_SUBSET_PARITY")
        self.assertEqual(x["formal_croissant_validation"], "NOT_RUN")

    def test_changed_source_requires_correction_before_capsule_delivery(self):
        x = research.study(DIR)
        self.assertEqual(x["mutated_source_changed_n"], 1)
        self.assertIn("training:synthetic-feature", x["mutated_dependency_nodes"])
        self.assertIn("claim:synthea-source-clean", x["mutated_dependency_nodes"])
        self.assertIn("capsule:synthea", x["mutated_dependency_nodes"])
        self.assertIn("x402:synthea-evidence", x["mutated_dependency_nodes"])
        self.assertEqual(x["root_ceremony"], "NOT_RUN")
        self.assertEqual(x["human_approval"], "NOT_OBTAINED")

    def test_unmodified_source_produces_no_new_hold(self):
        x = research.study(DIR)
        self.assertEqual(x["clean_source_changed_n"], 0)
        self.assertEqual(x["unmodified_monitor_status"], "MONITOR_NO_NEW_CHANGE")

    def test_corrupt_archive_member_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            for name in ("conditions.csv.gz", "source_acquisition.json",
                         "synthea_croissant_11.json"):
                (p / name).write_bytes((DIR / name).read_bytes())
            content = bytearray((p / "conditions.csv.gz").read_bytes())
            content[-5] ^= 1
            (p / "conditions.csv.gz").write_bytes(content)
            with self.assertRaises(research.SyntheaError):
                research.load(p)

    def test_forged_metadata_source_hash_rejected(self):
        manifest = lineage.baseline_manifest({"conditions.csv": self.raw})
        changed = copy.deepcopy(self.descriptor)
        changed["distribution"][0]["sha256"] = "f" * 64
        with self.assertRaises(lineage.ProvenanceError):
            lineage.inspect_croissant_subset(changed, manifest)

    def test_forged_baseline_rebase_rejected(self):
        altered = research.one_code_change(self.raw)
        real = lineage.baseline_manifest({"conditions.csv": self.raw})
        trusted = lineage.sha(lineage.canonical(real))
        forged = lineage.baseline_manifest({"conditions.csv": altered})
        with self.assertRaisesRegex(lineage.ProvenanceError, "trusted baseline"):
            lineage.impact(forged, {"conditions.csv": altered}, research.graph(),
                           trusted_manifest_sha256=trusted)

    def test_research_receipt_matches_regeneration_without_model(self):
        expected = json.loads((DIR / "study_receipt.json").read_text())
        self.assertEqual(research.study(DIR), expected)
        self.assertEqual(expected["source_csv_records"], 4017)
        self.assertEqual(expected["source_bytes_changed"], 1)
        self.assertEqual(expected["clinical_validity"], "NOT_MEASURED")
        self.assertEqual(expected["x402_paid_delivery"], "NOT_ATTEMPTED")


if __name__ == "__main__":
    unittest.main()
