"""Conformance fixtures are synthetic; no real model calls or payment."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "tools"))
import guardrail_evidence as ge

POLICY_HASH = "a" * 64
REQUEST_HASH = "b" * 64
BASE = dict(
    provider="nemo", provider_version="0.25.0",
    policy_id="test-policy-v1", policy_sha256=POLICY_HASH,
    request_sha256=REQUEST_HASH, observed_at="2026-12-01T02:00:00Z",
    stage="tool_call", fixture=True,
)


class CanonicalTests(unittest.TestCase):
    def test_order_is_stable(self):
        self.assertEqual(ge.canonical({"a": 1, "b": 2}),
                         ge.canonical({"b": 2, "a": 1}))

    def test_nonfinite_not_canonical(self):
        with self.assertRaises(ge.EvidenceError):
            ge.canonical({"score": float("nan")})

    def test_timestamp_needs_explicit_utc(self):
        for bad in ("2026-12-01", "2026-12-01T02:00:00+01:00",
                    "2026-12-01T02:00:00", "tomorrow"):
            with self.subTest(bad=bad), self.assertRaises(ge.EvidenceError):
                ge.utc_timestamp(bad)


class NemoTests(unittest.TestCase):
    def test_passed(self):
        self.assertEqual(ge.nemo_observation(
            {"status": "passed", "content": "secret"})["outcome"], "ALLOW")

    def test_modified(self):
        self.assertEqual(ge.nemo_observation(
            {"status": "modified", "content": "redacted"})["outcome"], "TRANSFORM")

    def test_blocked(self):
        self.assertEqual(ge.nemo_observation(
            {"status": "blocked", "rail": "content_safety", "reason": "secret"})
            ["outcome"], "BLOCK")

    def test_internal_failure_is_not_policy_block(self):
        self.assertEqual(ge.nemo_observation(
            {"status": "blocked", "content": ge.NEMO_INTERNAL_ERROR})
            ["outcome"], "ERROR")

    def test_tool_violation_only_records_type(self):
        data = {"status": "blocked", "reason": "top_secret",
                "content": "private_sentence",
                "tool_violations": [{
                    "violation_type": "tool_not_allowed", "tool_name": "unsafe_tool",
                    "reason": "confidential arguments", "tool_call_id": "call_1",
                }]}
        clean = ge.nemo_observation(data)
        self.assertEqual(clean["tool_violation_types"], ["tool_not_allowed"])
        self.assertEqual(clean["tool_violation_count"], 1)
        self.assertNotIn("private_sentence", json.dumps(clean))
        self.assertNotIn("top_secret", json.dumps(clean))
        self.assertNotIn("confidential arguments", json.dumps(clean))

    def test_unknown_status_fails(self):
        for status in ("allowed", "", "ok", None, 200):
            with self.subTest(status=status), self.assertRaises(ge.EvidenceError):
                ge.nemo_observation({"status": status})

    def test_contradictory_tool_violation_fails(self):
        with self.assertRaises(ge.EvidenceError):
            ge.nemo_observation({"status": "passed", "tool_violations": [
                {"violation_type": "tool_not_allowed"}]})

    def test_malformed_violation_fails(self):
        with self.assertRaises(ge.EvidenceError):
            ge.nemo_observation({"status": "blocked", "tool_violations": [5]})


class TrustyaiTests(unittest.TestCase):
    def observe(self, detections, **kw):
        args = dict(detector_ids=("hap",), threshold=0.7, http_status=200)
        args.update(kw)
        return ge.trustyai_observation({"detections": detections}, **args)

    def test_reported_high_detection(self):
        clean = self.observe([{
            "detector_id": "hap", "score": 0.96,
            "text": "private PII that must never be stored",
            "start": 0, "end": 10}])
        self.assertEqual(clean["outcome"], "BLOCK")
        self.assertNotIn("private PII", json.dumps(clean))

    def test_no_detection_with_complete_source(self):
        ob = self.observe([])
        self.assertEqual(ob["outcome"], "HOLD")
        self.assertIn("without enforcement evidence", ob["source_note"])

    def test_below_threshold(self):
        self.assertEqual(self.observe([{"detector_id": "hap", "score": 0.6}])
                         ["outcome"], "HOLD")

    def test_threshold_boundary(self):
        self.assertEqual(self.observe([{"detector_id": "hap", "score": 0.7}])
                         ["outcome"], "BLOCK")

    def test_unknown_detector_fails(self):
        with self.assertRaises(ge.EvidenceError):
            self.observe([{"detector_id": "unknown", "score": 0.9}])

    def test_bad_score_fails(self):
        for score in (float("nan"), 1.2, -0.1, "0.9", True, None):
            with self.subTest(score=score), self.assertRaises(ge.EvidenceError):
                self.observe([{"detector_id": "hap", "score": score}])

    def test_no_detector_policy_fails(self):
        with self.assertRaises(ge.EvidenceError):
            self.observe([], detector_ids=())

    def test_bad_transport_fails(self):
        for status in (0, 202, 404, 503, True):
            with self.subTest(status=status), self.assertRaises(ge.EvidenceError):
                self.observe([], http_status=status)

    def test_malformed_response_fails(self):
        with self.assertRaises(ge.EvidenceError):
            ge.trustyai_observation(
                {"warnings": []}, detector_ids=("hap",),
                threshold=0.7, http_status=200)


class ReceiptTests(unittest.TestCase):
    def candidate(self):
        return ge.make_candidate(ge.nemo_observation({
            "status": "blocked", "tool_violations":
                [{"violation_type": "tool_not_allowed"}]
        }), **BASE)

    def test_reproducible_digest(self):
        self.assertEqual(self.candidate(), self.candidate())
        self.assertTrue(ge.verify_candidate(self.candidate()))

    def test_no_implicit_approval(self):
        p = self.candidate()["candidate"]
        self.assertIs(p["authorised_for_action"], False)
        self.assertEqual(p["independent_receiver"], "NOT_RUN")
        self.assertEqual(p["human_approval"], "NOT_OBTAINED")
        self.assertEqual(p["cryptographic_status"], "UNSIGNED_CANDIDATE")

    def test_tampered_decision_detected(self):
        x = self.candidate()
        x["candidate"]["decision"] = "ALLOW"
        with self.assertRaisesRegex(ge.EvidenceError, "digest mismatch"):
            ge.verify_candidate(x)

    def test_tampered_authority_detected_even_with_recomputed_hash(self):
        x = self.candidate()
        x["candidate"]["authorised_for_action"] = True
        x["candidate_sha256"] = ge.digest(ge.canonical(x["candidate"]))
        with self.assertRaisesRegex(ge.EvidenceError, "authorise execution"):
            ge.verify_candidate(x)

    def test_fake_signature_rejected_even_with_recomputed_hash(self):
        x = self.candidate()
        x["candidate"]["cryptographic_status"] = "SIGNED"
        x["candidate_sha256"] = ge.digest(ge.canonical(x["candidate"]))
        with self.assertRaises(ge.EvidenceError):
            ge.verify_candidate(x)

    def test_false_receiver_rejected_even_with_recomputed_hash(self):
        x = self.candidate()
        x["candidate"]["independent_receiver"] = "ACCEPTED"
        x["candidate_sha256"] = ge.digest(ge.canonical(x["candidate"]))
        with self.assertRaises(ge.EvidenceError):
            ge.verify_candidate(x)

    def test_unknown_observation_fields_rejected(self):
        observation = ge.nemo_observation({"status": "passed"})
        observation["raw_content"] = "private payload"
        with self.assertRaisesRegex(ge.EvidenceError, "raw content prohibited"):
            ge.make_candidate(observation, **BASE)

    def test_bad_policy_digest_rejected(self):
        args = dict(BASE)
        args["policy_sha256"] = "not-a-digest"
        with self.assertRaises(ge.EvidenceError):
            ge.make_candidate(ge.nemo_observation({"status": "passed"}), **args)

    def test_unpinned_datetime_rejected(self):
        args = dict(BASE)
        args["observed_at"] = "yesterday"
        with self.assertRaises(ge.EvidenceError):
            ge.make_candidate(ge.nemo_observation({"status": "passed"}), **args)

    def test_bad_schema_rejected(self):
        x = self.candidate()
        x["candidate"]["schema"] = "imaginary-v2"
        x["candidate_sha256"] = ge.digest(ge.canonical(x["candidate"]))
        with self.assertRaises(ge.EvidenceError):
            ge.verify_candidate(x)

    def test_provider_context_pinned(self):
        args = dict(BASE)
        args["provider"] = "trustyai"
        args["provider_version"] = "3.5"
        args["stage"] = "input"
        x = ge.make_candidate(
            ge.trustyai_observation({"detections": []},
                detector_ids=("hap",), threshold=0.7, http_status=200),
            **args)
        self.assertTrue(ge.verify_candidate(x))
        self.assertEqual(x["candidate"]["provider"], "trustyai")

    def test_cli_produces_verifiable_envelope(self):
        with tempfile.TemporaryDirectory() as td:
            source = Path(td) / "raw.json"
            out = Path(td) / "candidate.json"
            source.write_text('{"status":"blocked","content":"secret"}', "utf-8")
            cmd = [sys.executable, str(HERE / "tools" / "guardrail_evidence.py"),
                   "--provider", "nemo", "--input-json", str(source),
                   "--policy-id", BASE["policy_id"],
                   "--policy-sha256", BASE["policy_sha256"],
                   "--request-sha256", BASE["request_sha256"],
                   "--provider-version", BASE["provider_version"],
                   "--observed-at", BASE["observed_at"], "--fixture"]
            run = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertNotIn("secret", run.stdout)
            out.write_text(run.stdout, "utf-8")
            check = subprocess.run([sys.executable, str(HERE / "tools" /
                         "guardrail_evidence.py"), "--verify", str(out)],
                         capture_output=True, text=True)
            self.assertEqual(check.returncode, 0, check.stderr)
            self.assertIn("UNSIGNED", check.stdout)


if __name__ == "__main__":
    unittest.main()
