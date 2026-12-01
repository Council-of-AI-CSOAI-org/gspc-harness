"""Cryptographic readback on actual archived public correction and DID bytes."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import verify_public_corrections as verifier
DIR = ROOT / "evidence" / "corrections-attestation-20261201"


def snapshots():
    return json.loads((DIR/"corrections.json").read_text()), json.loads((DIR/"did.json").read_text())


class CorrectionSignatureTests(unittest.TestCase):
    def test_genuine_archived_content_and_did_signature(self):
        d=verifier.read_archive(DIR)
        self.assertEqual(d["status"],"PASS_INDEPENDENT_BODY_AND_DID_SIGNATURE")
        self.assertEqual(d["correction_count"],97)
        self.assertEqual(d["signed_canonical_body_bytes"],259333)
        self.assertEqual(d["signed_canonical_body_sha256"],
                         "5cd2f75a50c5396076e7eb09bd999e094b1f898fa3f76cf2512a15c660227574")
        self.assertTrue(d["signature_verified_with_independently_retrieved_did"])

    def test_content_tamper_denied_even_if_self_check_claims_valid(self):
        c,d=snapshots()
        c["corrections"][0]["what_was_wrong"]="silently replaced with false assertion"
        c["signature_check"]["state"]="VALID"
        with self.assertRaisesRegex(verifier.CorrectionError,"body digest"):
            verifier.verify(c,d)

    def test_correction_removal_denied(self):
        c,d=snapshots()
        c["corrections"].pop()
        with self.assertRaises(verifier.CorrectionError):
            verifier.verify(c,d)

    def test_detached_attestation_changed_denied(self):
        c,d=snapshots()
        c["signature"]["attestation"]["signed_at"]="2026-12-01T03:55:00Z"
        with self.assertRaises(verifier.CorrectionError):
            verifier.verify(c,d)

    def test_ed25519_signature_tamper_denied(self):
        c,d=snapshots()
        c["signature"]["signature"]="00"*64
        with self.assertRaisesRegex(verifier.CorrectionError,"Ed25519 signature"):
            verifier.verify(c,d)

    def test_did_public_key_substitution_denied(self):
        c,d=snapshots()
        for x in d["verificationMethod"]:
            if x.get("id")=="did:web:csoai.org#board-attestation-1":
                x["publicKeyJwk"]["x"]="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
        with self.assertRaises(verifier.CorrectionError):
            verifier.verify(c,d)

    def test_signer_key_must_match_did_public_key(self):
        c,d=snapshots()
        c["signature"]["signer"]="f"*64
        with self.assertRaisesRegex(verifier.CorrectionError,"Ed25519 signature verification failed"):
            verifier.verify(c,d)

    def test_duplicate_did_key_refused(self):
        c,d=snapshots()
        x=[m for m in d["verificationMethod"] if m.get("id")==c["signature"]["did"]][0]
        d["verificationMethod"].append(copy.deepcopy(x))
        with self.assertRaisesRegex(verifier.CorrectionError,"not uniquely"):
            verifier.verify(c,d)

    def test_unsigned_self_check_claim_not_used_as_evidence(self):
        c,d=snapshots()
        c["signature_check"]={"state":"MANIPULATED"}
        actual=verifier.verify(c,d)
        self.assertEqual(actual["status"],"PASS_INDEPENDENT_BODY_AND_DID_SIGNATURE")
        self.assertEqual(actual["public_wrapper_signature_status"],
                         "SELF_REPORTED_NOT_USED_FOR_VERDICT")

    def test_unsigned_latency_can_change_without_breaking_signature(self):
        c,d=snapshots()
        c["correction_latency"]["exact"]=999
        actual=verifier.verify(c,d)
        self.assertTrue(actual["signature_verified_with_independently_retrieved_did"])
        self.assertFalse(actual["latency_metadata_signed"])
        self.assertEqual(actual["latency_unsigned_observation"]["exact"],999)

    def test_explicit_no_append_only_claim_remains(self):
        c,d=snapshots()
        v=verifier.verify(c,d)
        self.assertEqual(v["append_only_storage"],"NOT_CLAIMED_BY_SOURCE")
        self.assertEqual(v["human_approval_for_this_new_study"],"NOT_OBTAINED")
        self.assertEqual(v["new_root_ceremony"],"NOT_RUN")

    def test_forged_append_only_policy_changes_signed_body(self):
        c,d=snapshots()
        c["policy"]="Append-only storage proven."
        with self.assertRaises(verifier.CorrectionError):
            verifier.verify(c,d)

    def test_source_acquisition_digest_tamper_refused(self):
        manifest=json.loads((DIR/"source_acquisition.json").read_text())
        manifest["sources"]["did.json"]["source_sha256"]="f"*64
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            for name in ("did.json","corrections.json"):
                (p/name).write_bytes((DIR/name).read_bytes())
            (p/"source_acquisition.json").write_text(json.dumps(manifest))
            with self.assertRaisesRegex(verifier.CorrectionError,"source acquisition"):
                verifier.read_archive(p)


if __name__=="__main__":
    unittest.main()
