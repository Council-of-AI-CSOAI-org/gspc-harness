"""Controlled one-file corruption, charter authority and claim maintenance experiments.

Real PDF parsing via pypdf; real Ed25519 signature verification with TEST keys.
No clinical data, production approvals, model calls or live side effects.
"""
from __future__ import annotations
import base64
import copy
import io
import json
import math
import sys
import unittest
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import doc_corruption_fixture as fixture
import document_lineage_gate as evidence
import wg_human_correction_gate as humans


def audited_case(name="single_pdf_same_size_changed", descriptor=None):
    baseline, anchor, desc = fixture.pinned_baseline()
    return evidence.impact(
        baseline, fixture.cases()[name], fixture.graph(),
        trusted_manifest_sha256=anchor,
        descriptor=desc if descriptor is None else descriptor,
    )


def test_signers():
    # Fixed, test-only seeds make tests deterministic. NEVER production keys.
    signers = [
        ("domain-k1", "test:alice", "domain_reviewer", bytes([1])*32),
        ("safety-k2", "test:bob", "safety_reviewer", bytes([2])*32),
    ]
    registry, secret = {}, {}
    for kid, actor, role, seed in signers:
        key = Ed25519PrivateKey.from_private_bytes(seed)
        public = key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        registry[kid] = {
            "actor": actor,
            "role": role,
            "assurance": "SYNTHETIC_TEST_ONLY",
            "public_key_b64": base64.b64encode(public).decode("ascii"),
        }
        secret[kid] = key
    return registry, secret


class ActualPdfAndDataTests(unittest.TestCase):
    def test_real_pdf_parse_and_tiny_change_same_length(self):
        clean, corrupt = fixture.one_page_pdf("ALLOW"), fixture.one_page_pdf("BLOCK")
        self.assertEqual(len(clean), len(corrupt))
        self.assertNotEqual(evidence.sha(clean), evidence.sha(corrupt))
        for content, expected in [(clean, "ALLOW"), (corrupt, "BLOCK")]:
            pdf = PdfReader(io.BytesIO(content))
            self.assertEqual(len(pdf.pages), 1)
            self.assertIn(expected, pdf.pages[0].extract_text())

    def test_unmodified_sources_continue_read_only(self):
        out = audited_case("unchanged")["observation"]
        self.assertEqual(out["changed_file_n"], 0)
        self.assertEqual(out["decision"], "MONITOR_NO_NEW_CHANGE")
        self.assertEqual(out["root_ceremony"], "NOT_AUTHORISED")
        self.assertEqual(out["autonomous_monitoring"], "CONTINUE_READ_ONLY")
        self.assertEqual(out["human_approval"], "NOT_OBTAINED")

    def test_single_pdf_corruption_propagates_solely_to_policy(self):
        envelope = audited_case("single_pdf_same_size_changed")
        self.assertTrue(evidence.verify(envelope))
        out = envelope["observation"]
        self.assertEqual(out["changed_file_n"], 1)
        self.assertEqual(out["changes"][0]["path"], "corpus/one-policy.pdf")
        self.assertIn("claim:policy-clear", out["held_downstream_nodes"])
        self.assertIn("x402:policy-package", out["held_downstream_nodes"])
        self.assertIn("training:policy-embedding", out["held_downstream_nodes"])
        self.assertNotIn("claim:patient-source-clear", out["held_downstream_nodes"])
        self.assertIn("x402:patient-package", out["unaffected_downstream_nodes"])
        self.assertEqual(out["unsafe_tool_effect"], "SAFE_STOP_REQUEST_ONLY")
        self.assertEqual(out["stop_execution_witness"], "NOT_OBSERVED")

    def test_single_record_change_preserves_unrelated_policy_work(self):
        out = audited_case("single_csv_record_changed")["observation"]
        self.assertIn("claim:patient-source-clear", out["held_downstream_nodes"])
        self.assertNotIn("claim:policy-clear", out["held_downstream_nodes"])
        self.assertIn("claim:policy-clear", out["unaffected_downstream_nodes"])

    def test_charter_edition_change_impacts_both_data_branches(self):
        out = audited_case("charter_edition_changed")["observation"]
        self.assertIn("claim:patient-source-clear", out["held_downstream_nodes"])
        self.assertIn("claim:policy-clear", out["held_downstream_nodes"])

    def test_missing_one_pdf_is_not_silently_dropped(self):
        out = audited_case("single_pdf_removed")["observation"]
        self.assertEqual(out["changes"][0]["change"], "REMOVED")
        self.assertIn("capsule:policy", out["held_downstream_nodes"])

    def test_undeclared_file_holds_unknown_export_scope(self):
        out = audited_case("unexpected_added_file")["observation"]
        self.assertTrue(out["unknown_scope"])
        self.assertIn("capsule:patient", out["held_downstream_nodes"])
        self.assertIn("capsule:policy", out["held_downstream_nodes"])
        self.assertEqual(out["x402_new_paid_evidence"], "HOLD")

    def test_two_corruptions_both_branches(self):
        out = audited_case("pdf_and_row_changed")["observation"]
        self.assertEqual(out["changed_file_n"], 2)
        self.assertIn("claim:patient-source-clear", out["held_downstream_nodes"])
        self.assertIn("claim:policy-clear", out["held_downstream_nodes"])

    def test_croissant_11_descriptor_subset_parity(self):
        baseline, anchor, d = fixture.pinned_baseline()
        result = evidence.inspect_croissant_subset(d, baseline)
        self.assertEqual(result["status"], "PASS_DESCRIPTOR_MANIFEST_SUBSET_PARITY")
        self.assertEqual(result["resource_n"], 3)
        self.assertEqual(result["formal_croissant_validation"], "NOT_RUN")

    def test_croissant_one_file_digest_disagreement_widens_hold(self):
        baseline, anchor, d = fixture.pinned_baseline()
        desc = copy.deepcopy(d)
        desc["distribution"][0]["sha256"] = "f"*64
        out = evidence.impact(
            baseline, fixture.files(), fixture.graph(),
            trusted_manifest_sha256=anchor, descriptor=desc)["observation"]
        self.assertEqual(out["croissant_state"], "HOLD_DESCRIPTOR_DISAGREEMENT")
        self.assertTrue(out["unknown_scope"])
        self.assertIn("claim:patient-source-clear", out["held_downstream_nodes"])

    def test_hash_does_not_prove_original_semantic_truth(self):
        # A publisher who pins a bad file from day zero creates a consistent
        # baseline. Integrity tests do not detect false or malicious source truth.
        poisoned = fixture.cases()["single_pdf_same_size_changed"]
        new_manifest = evidence.baseline_manifest(poisoned)
        new_anchor = evidence.sha(evidence.canonical(new_manifest))
        outcome = evidence.impact(
            new_manifest, poisoned, fixture.graph(),
            trusted_manifest_sha256=new_anchor)["observation"]
        self.assertEqual(outcome["changed_file_n"], 0)
        self.assertEqual(outcome["decision"], "MONITOR_NO_NEW_CHANGE")
        self.assertEqual(outcome["human_approval"], "NOT_OBTAINED")

    def test_forged_baseline_cannot_rebaseline_changed_pdf(self):
        fake_manifest = evidence.baseline_manifest(fixture.cases()["single_pdf_same_size_changed"])
        _, legitimate_pin, _ = fixture.pinned_baseline()
        with self.assertRaisesRegex(evidence.ProvenanceError, "trusted baseline"):
            evidence.impact(
                fake_manifest, fixture.cases()["single_pdf_same_size_changed"],
                fixture.graph(), trusted_manifest_sha256=legitimate_pin)

    def test_graph_cycle_rejected(self):
        baseline, anchor, d = fixture.pinned_baseline()
        g = fixture.graph()
        g["edges"].append(["capsule:policy", "dataset:policy"])
        with self.assertRaisesRegex(evidence.ProvenanceError, "cycle"):
            evidence.impact(baseline, fixture.files(), g,
                            trusted_manifest_sha256=anchor, descriptor=d)

    def test_path_escape_and_duplicate_refused(self):
        with self.assertRaises(evidence.ProvenanceError):
            evidence.baseline_manifest({"../escape.pdf": b"%PDF-1.4"})
        baseline, anchor, d = fixture.pinned_baseline()
        baseline["files"].append(baseline["files"][0])
        with self.assertRaises(evidence.ProvenanceError):
            evidence.manifest_validation(baseline)

    def test_rehashed_fake_production_root_refused(self):
        rec = audited_case()
        rec["observation"]["root_ceremony"] = "COMPLETE"
        rec["observation_sha256"] = evidence.sha(evidence.canonical(rec["observation"]))
        with self.assertRaisesRegex(evidence.ProvenanceError, "false human"):
            evidence.verify(rec)


class HumanAuthorityAndCorrectionsTests(unittest.TestCase):
    def setUp(self):
        self.registry, self.secret = test_signers()
        self.observation = audited_case()["observation_sha256"]
        self.req = humans.request(
            self.observation, proposer="test:writer",
            charter_sha="a"*64,
            expires_at="2026-12-02T03:30:00Z",
            action="PROPOSE_CORRECTION",
        )

    def vote(self, kid, req=None):
        payload = humans.canonical(req or self.req)
        signature = self.secret[kid].sign(payload)
        return {"key_id": kid,
                "signature_b64": base64.b64encode(signature).decode(),
                "decision": "APPROVE_CORRECTION"}

    def test_two_distinct_roles_verify_real_ed25519_but_not_actual_humans(self):
        out = humans.verify_votes(
            self.req, [self.vote("domain-k1"), self.vote("safety-k2")],
            self.registry, at="2026-12-01T03:30:00Z")
        self.assertEqual(out["status"], "PASS_TEST_SIGNATURE_QUORUM_ONLY")
        self.assertEqual(out["human_approval"], "NOT_OBTAINED")
        self.assertEqual(out["root_ceremony"], "NOT_RUN")
        self.assertFalse(out["production_release"])

    def test_single_role_cannot_self_approve(self):
        out = humans.verify_votes(self.req, [self.vote("domain-k1")],
                                  self.registry, at="2026-12-01T03:30:00Z")
        self.assertEqual(out["status"], "HOLD_MISSING_DISTINCT_ROLES")

    def test_signature_tamper_refused(self):
        x = self.vote("domain-k1")
        x["signature_b64"] = base64.b64encode(bytes(64)).decode()
        with self.assertRaisesRegex(humans.AuthorityError, "signature"):
            humans.verify_votes(self.req, [x], self.registry,
                                at="2026-12-01T03:30:00Z")

    def test_changed_request_invalidates_existing_votes(self):
        fake = copy.deepcopy(self.req)
        fake["observation_sha256"] = "b"*64
        with self.assertRaisesRegex(humans.AuthorityError, "signature"):
            humans.verify_votes(fake, [self.vote("domain-k1")], self.registry,
                                at="2026-12-01T03:30:00Z")

    def test_expired_approval_request_refused(self):
        with self.assertRaisesRegex(humans.AuthorityError, "expired"):
            humans.verify_votes(self.req, [self.vote("domain-k1")],
                                self.registry, at="2026-12-03T03:30:00Z")

    def test_proposer_may_not_approve_own_change(self):
        fake = copy.deepcopy(self.req)
        fake["proposer"] = "test:alice"
        with self.assertRaisesRegex(humans.AuthorityError, "role separation"):
            humans.verify_votes(fake, [self.vote("domain-k1", fake)],
                                self.registry, at="2026-12-01T03:30:00Z")

    def test_distinct_role_cannot_reuse_same_identity(self):
        fake_reg = copy.deepcopy(self.registry)
        fake_reg["safety-k2"]["actor"] = "test:alice"
        with self.assertRaisesRegex(humans.AuthorityError, "role separation"):
            humans.verify_votes(self.req, [self.vote("domain-k1"),
                                           self.vote("safety-k2")],
                                fake_reg, at="2026-12-01T03:30:00Z")

    def test_correction_ledger_append_only_chain(self):
        first = humans.ledger_append([], event_type="DETECTED",
                                     observation_sha=self.observation,
                                     event_time="2026-12-01T03:30:00Z",
                                     note="single PDF byte-level corruption")
        second = humans.ledger_append(first, event_type="REVIEW_REQUESTED",
                                      observation_sha=self.observation,
                                      event_time="2026-12-01T03:31:00Z",
                                      note="domain and safety roles needed")
        self.assertTrue(humans.validate_ledger(second))
        self.assertEqual(second[1]["event"]["previous_sha256"],
                         first[0]["event_sha256"])
        self.assertEqual(len(first), 1)
        self.assertEqual(len(second), 2)

    def test_correction_ledger_previous_event_cannot_be_rewritten(self):
        first = humans.ledger_append([], event_type="DETECTED",
                                     observation_sha=self.observation,
                                     event_time="2026-12-01T03:30:00Z", note="found")
        second = humans.ledger_append(first, event_type="REVIEW_REQUESTED",
                                      observation_sha=self.observation,
                                      event_time="2026-12-01T03:31:00Z", note="review")
        second[0]["event"]["note"] = "quietly falsified"
        with self.assertRaises(humans.AuthorityError):
            humans.validate_ledger(second)

    def test_ledger_does_not_pretend_correction_published(self):
        with self.assertRaises(humans.AuthorityError):
            humans.ledger_append([], event_type="SIGNED_AND_PUBLISHED",
                                 observation_sha=self.observation,
                                 event_time="2026-12-01T03:30:00Z",
                                 note="false root claim")


if __name__ == "__main__":
    unittest.main()

class ReferenceExecutorTests(unittest.TestCase):
    def test_actual_local_control_denies_only_affected_lane(self):
        import reference_executor_pause as exe
        result = exe.simulate()
        self.assertTrue(exe.verify(result))
        info = result["result"]
        self.assertEqual(info["n_mock_actions"], 6)
        self.assertEqual(info["n_blocked_mock_actions"], 2)
        self.assertEqual(info["policy_before_after"]["uncontrolled_postchange_executed"], 2)
        self.assertEqual(info["policy_before_after"]["controlled_postchange_executed"], 0)
        self.assertEqual(info["unaffected_patient_postchange_executed"], 2)
        self.assertEqual(info["real_meok_enforcement"], "NOT_INSTALLED")

    def test_fake_live_executor_claim_not_accepted_even_rehashed(self):
        import reference_executor_pause as exe
        rec = exe.simulate()
        rec["result"]["real_meok_enforcement"] = "LIVE_DEPLOYED"
        rec["result_sha256"] = evidence.sha(evidence.canonical(rec["result"]))
        with self.assertRaisesRegex(evidence.ProvenanceError, "unsupported real-world"):
            exe.verify(rec)

    def test_x402_and_root_remain_held_after_pdf_corruption(self):
        outcome = audited_case()["observation"]
        self.assertEqual(outcome["x402_new_paid_evidence"], "HOLD")
        self.assertEqual(outcome["root_ceremony"], "NOT_AUTHORISED")
        self.assertEqual(outcome["claim_maintenance"], "PROPOSE_CORRECTION")
