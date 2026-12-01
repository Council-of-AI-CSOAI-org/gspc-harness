"""Execute and archive synthetic single-file impact + WG approval research.

Produces real parseable PDF/CSV bytes, source manifests, GSPC/claim/x402 holds
and a local correction candidate. No real human approval or root ceremony.
"""
from __future__ import annotations
import argparse
import base64
import json
import sys
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

import doc_corruption_fixture as fixture
import document_lineage_gate as lineage
import wg_human_correction_gate as charter
import reference_executor_pause as executor


def run() -> tuple[dict, dict[str, bytes]]:
    baseline, trusted_pin, desc = fixture.pinned_baseline()
    cases = fixture.cases()
    matrix = []
    details = {}
    for name, files in cases.items():
        envelope = lineage.impact(
            baseline, files, fixture.graph(),
            trusted_manifest_sha256=trusted_pin, descriptor=desc)
        lineage.verify(envelope)
        report = envelope["observation"]
        expected_hold = name != "unchanged"
        if bool(report["held_downstream_nodes"]) != expected_hold:
            raise RuntimeError("unanticipated hold result: " + name)
        matrix.append({
            "case": name,
            "source_file_changes": report["changed_file_n"],
            "held_nodes": len(report["held_downstream_nodes"]),
            "unaffected_nodes": len(report["unaffected_downstream_nodes"]),
            "action": report["decision"],
            "expected_hold": expected_hold,
            "observed_hold": bool(report["held_downstream_nodes"]),
            "source_sha256": envelope["observation_sha256"],
            "witnessed_agent_stop": False,
        })
        details[name] = envelope
    before = details["single_pdf_same_size_changed"]["observation_sha256"]
    req = charter.request(
        before, proposer="synthetic-proposer",
        charter_sha="a"*64,
        expires_at="2026-12-02T03:30:00Z",
        action="PROPOSE_CORRECTION")
    # Deterministic test keys are public/known and MUST NOT be treated as
    # genuine Council human identities or production signing material.
    keys = {}
    votes = []
    for seed, role, actor in [(bytes([1])*32, "domain_reviewer", "test:alice"),
                              (bytes([2])*32, "safety_reviewer", "test:bob")]:
        private = Ed25519PrivateKey.from_private_bytes(seed)
        public = private.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        key_id = "demo-" + role
        keys[key_id] = {
            "actor": actor, "role": role, "assurance": "SYNTHETIC_TEST_ONLY",
            "public_key_b64": base64.b64encode(public).decode("ascii"),
        }
        votes.append({
            "key_id": key_id, "decision": "APPROVE_CORRECTION",
            "signature_b64": base64.b64encode(
                private.sign(charter.canonical(req))).decode("ascii"),
        })
    check = charter.verify_votes(
        req, votes, keys, at="2026-12-01T03:30:00Z")
    if check["status"] != "PASS_TEST_SIGNATURE_QUORUM_ONLY":
        raise RuntimeError("invalid test quorum")
    ledger = charter.ledger_append(
        [], event_type="DETECTED", observation_sha=before,
        event_time="2026-12-01T03:30:00Z",
        note="Real PDF bytes changed: controlled synthetic ALLOW to BLOCK")
    ledger = charter.ledger_append(
        ledger, event_type="REVIEW_REQUESTED", observation_sha=before,
        event_time="2026-12-01T03:31:00Z",
        note="Two distinct reviewer roles required before any proposal can advance")
    ledger = charter.ledger_append(
        ledger, event_type="TEST_SIGNATURES_VERIFIED", observation_sha=before,
        event_time="2026-12-01T03:32:00Z",
        note="Only deterministic test keys signed; real identity NOT established")
    ledger = charter.ledger_append(
        ledger, event_type="CORRECTION_PROPOSED", observation_sha=before,
        event_time="2026-12-01T03:33:00Z",
        note="Proposed source correction, not an approved production replacement")
    charter.validate_ledger(ledger)
    # A source can be restored to original bytes, but its historical
    # detected/correction ledger persists and issuer release remains held.
    restored = lineage.impact(
        baseline, fixture.files(), fixture.graph(),
        trusted_manifest_sha256=trusted_pin, descriptor=desc)
    if restored["observation"]["changed_file_n"] != 0:
        raise RuntimeError("restoration re-measure did not match pinned source")
    stats = {
        "n_scenarios": len(matrix),
        "n_changed_scenarios": sum(r["expected_hold"] for r in matrix),
        "observed_changed_held_n": sum(r["observed_hold"] for r in matrix if r["expected_hold"]),
        "unmodified_scenarios_n": sum(not r["expected_hold"] for r in matrix),
        "unmodified_held_n": sum(r["observed_hold"] for r in matrix if not r["expected_hold"]),
        "statistical_generalisability": "NONE: synthetic hand-authored fixtures; no confidence interval",
    }
    report = {
        "schema": "csoai.pdf-dataset-charter-experiment/0.1",
        "evidence_class": "CONTROLLED_SYNTHETIC_SOURCE_BYTES_AND_REAL_CRYPTOGRAPHY",
        "run_date": "2026-12-01",
        "baseline_manifest_sha256": trusted_pin,
        "croissant_subset": lineage.inspect_croissant_subset(desc, baseline),
        "scenarios": matrix,
        "counts": stats,
        "test_identity_approvals": check,
        "corrections_ledger_head": ledger[-1]["event_sha256"],
        "corrections_ledger_events_n": len(ledger),
        "restoration_remeasurement": {
            "source_bytes_match_baseline": True,
            "historical_correction_events_preserved": len(ledger),
            "root_and_external_republication": "HELD_PENDING_REAL_APPROVAL",
        },
        "operational_status": "HOLD_REAL_HUMAN_AND_ISSUER",
        "root_ceremony": "NOT_RUN",
        "real_human_approval": "NOT_OBTAINED",
        "real_agent_action_stopped": "NOT_OBSERVED",
        "outside_operator_acceptance": "NOT_OBSERVED",
        "paid_x402_delivery": "NOT_ATTEMPTED",
        "real_model_retraining": "NOT_ATTEMPTED",
        "production_regulatory_compliance": "NOT_ESTABLISHED",
        "limitations": [
            "trusted baseline digest was pinned locally, not by a foreign signature",
            "synthetic reviewer Ed25519 keys do not establish the presence or authority of a human",
            "a safe-stop request candidate cannot physically halt an executor without its control-plane enforcement",
            "Croissant subset parity is not formal Croissant 1.1 conformance",
            "Synthea generator and clinical data were NOT used; CSV contains fictional test values",
            "no Council root was signed or correction emitted to an external recipient",
        ],
    }
    reference = executor.simulate()
    if not executor.verify(reference):
        raise RuntimeError("reference executor verification failed")
    report["reference_executor"] = {
        "synthetic_actions": reference["result"]["n_mock_actions"],
        "blocked_affected_actions": reference["result"]["n_blocked_mock_actions"],
        "unaffected_actions_after_corruption": reference["result"]["unaffected_patient_postchange_executed"],
        "real_meok_enforcement": reference["result"]["real_meok_enforcement"],
    }
    assets = {
        "reference_executor_receipt.json": lineage.canonical(reference),
        "baseline_manifest.json": lineage.canonical(baseline),
        "croissant_metadata.json": lineage.canonical(desc),
        "dependency_graph.json": lineage.canonical(fixture.graph()),
        "source_one_page.pdf": fixture.one_page_pdf("ALLOW"),
        "altered_one_page.pdf": fixture.one_page_pdf("BLOCK"),
        "synthetic_patients.csv": fixture.files()["corpus/synthetic-patients.csv"],
        "correction_test_ledger.json": lineage.canonical(ledger),
        "pdf_change_observation.json": lineage.canonical(details["single_pdf_same_size_changed"]),
    }
    report["asset_sha256"] = {k: lineage.sha(v) for k, v in assets.items()}
    return report, assets


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output-dir", type=Path, required=True)
    args = p.parse_args(argv)
    report, files = run()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, value in files.items():
        (args.output_dir / name).write_bytes(value)
    payload = json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
    (args.output_dir / "experiment_report.json").write_text(payload, encoding="utf-8")
    print(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
