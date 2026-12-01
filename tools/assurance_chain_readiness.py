"""Composite, fail-closed readiness verdict from actual archived Council evidence.

Combines source drift, source-control mapping, raw GSPC score parity and x402
challenge semantics. Never signs, charges, claims recipient acceptance, or
substitutes component parity for operational readiness.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path

import threat_source_replay as source
import impact_gate
import score_integrity_gate
import x402_challenge_gate

SCHEMA = "csoai.assurance-chain-readiness/0.1"


class ChainError(ValueError):
    pass


def build(source_envelope, impact_envelope, score_result, challenges):
    if not source.verify(source_envelope):
        raise ChainError("source drift digest mismatch")
    if not impact_gate.verify(impact_envelope):
        raise ChainError("source-control mapping digest mismatch")
    src = source_envelope["measurement"]
    imp = impact_envelope["impact"]
    if imp.get("source_measurement_sha256") != source_envelope["measurement_sha256"]:
        raise ChainError("impact mapping binds to a different source measurement")
    if score_result.get("status") != "PASS_SOURCE_SCORE_PARITY":
        raise ChainError("GSPC raw-score parity held")
    if score_result.get("eligible_for_capsule_issuance") is not False:
        raise ChainError("score gate must not grant capsule signing")
    if score_result.get("eligible_for_public_score") is not False:
        raise ChainError("score gate must not grant public model quotation")
    if len(challenges) != 2 or any(
        c.get("status") != "PASS_CHALLENGE_PARITY" or
        c.get("payment_settlement") != "NOT_ATTEMPTED" or
        c.get("paid_customer_claim") is not False
        for c in challenges.values()
    ):
        raise ChainError("x402 challenge parity or nonpayment state failed")
    if {c["requirements"][0]["amount_atomic"] for c in challenges.values()} != {"0", "20000"}:
        raise ChainError("unexpected challenge quotation fixture")
    if src.get("capsule_signature") != "NOT_ISSUED" or imp.get("capsule_signature") != "NOT_ISSUED":
        raise ChainError("unverified production capsule promotion")
    if imp.get("human_approval") != "NOT_OBTAINED":
        raise ChainError("unverified human approval")
    if src.get("x402_payment") != "NOT_ATTEMPTED":
        raise ChainError("unverified paid delivery")
    source_diff = src.get("cisa_source_drift", {})
    caps = src.get("council_capsule_index", {})
    if not isinstance(caps.get("not_updated_adapters"), list):
        raise ChainError("missing adapter freshness state")
    out = {
        "schema": SCHEMA,
        "evidence_class": "ARCHIVED_LIVE_SOURCE_PLUS_SYNTHETIC_CONTROL_AND_MOCK_GSPC",
        "source_sha256": source_envelope["measurement_sha256"],
        "impact_sha256": impact_envelope["impact_sha256"],
        "gspc_eval_sha256": score_result["source_sha256"],
        "x402_header_sha256": {k:v["header_sha256"] for k,v in challenges.items()},
        "source_added_cves": source_diff.get("added_n"),
        "source_modified_cves": source_diff.get("modified_existing_n"),
        "source_removed_cves": source_diff.get("removed_n"),
        "stale_adapters_n": len(caps["not_updated_adapters"]),
        "synthetic_review_required_n": imp.get("review_required_n"),
        "synthetic_unmapped_changed_cves_n": imp.get("unmapped_changed_cve_n"),
        "stages": {
            "external_source_drift": "VERIFIED_SCOPED_ARCHIVE",
            "source_to_control_mapping": "SYNTHETIC_HUMAN_REVIEW_REQUIRED",
            "gspc_raw_score_integrity": "PASS_MOCK_SCORE_PARITY_ONLY",
            "live_guardrail_and_executor_effect": "NOT_RUN",
            "existing_capsule_issuer": "NOT_ISSUED",
            "existing_merkle_signature_receiver": "NOT_RUN",
            "independent_recipient_correction_ack": "NOT_OBSERVED",
            "x402_payment_challenge": "PASS_TWO_ARCHIVED_402_QUOTES",
            "x402_actual_settlement": "NOT_ATTEMPTED",
            "x402_delivered_bytes_and_buyer_ack": "NOT_OBSERVED",
        },
        "status": "HOLD_REQUIRED_ADVANCED_GATES",
        "production_ready": False,
        "new_capsule_signed": False,
        "approved_to_charge": False,
        "customer_adoption_proven": False,
        "human_approval": "NOT_OBTAINED",
        "third_party_acceptance": "NOT_OBSERVED",
        "limitations": [
            "sample-scoring evidence comes from mock provider and cannot support a real model-performance statement",
            "x402 402 quotes are not facilitator settlement or delivered signed artifacts",
            "source-control mapping is a synthetic proposal, not legally or operationally approved",
            "content hashes establish local integrity only, not independent origin signatures",
        ],
    }
    return {"readiness": out, "readiness_sha256": source.digest(source.canonical(out))}


def verify(envelope):
    if not isinstance(envelope, dict) or set(envelope) != {"readiness", "readiness_sha256"}:
        raise ChainError("invalid readiness envelope")
    r = envelope["readiness"]
    if not isinstance(r, dict) or r.get("schema") != SCHEMA:
        raise ChainError("invalid schema")
    if (r.get("status") != "HOLD_REQUIRED_ADVANCED_GATES" or
        r.get("production_ready") is not False or
        r.get("approved_to_charge") is not False or
        r.get("new_capsule_signed") is not False or
        r.get("human_approval") != "NOT_OBTAINED" or
        r.get("third_party_acceptance") != "NOT_OBSERVED"):
        raise ChainError("false readiness, authority or approval promotion")
    if source.digest(source.canonical(r)) != envelope["readiness_sha256"]:
        raise ChainError("readiness digest mismatch")
    return True


def from_archives(root: Path):
    source_envelope = json.loads((root / "reports/2026-12-01-live-source-measurement.json").read_text())
    impact_envelope = json.loads((root / "reports/2026-12-01-synthetic-impact.json").read_text())
    score = score_integrity_gate.assess(root / "evidence/gspc-missingness-20261201/after.eval")
    directory = root / "evidence/x402-challenge-20261201"
    manifest = json.loads((directory / "acquisition.json").read_text())
    challenges = {stem: x402_challenge_gate.assess(directory, stem, manifest)
                  for stem in ("proof", "free-door")}
    return build(source_envelope, impact_envelope, score, challenges)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument("--output", type=Path)
    a=p.parse_args(argv)
    try:
        out=from_archives(a.repo_root)
        verify(out)
    except (ChainError, OSError, ValueError, KeyError, source.MeasureError,
            impact_gate.ImpactError, x402_challenge_gate.ChallengeError) as e:
        print(json.dumps({"status": "HOLD_INVALID_INPUT", "error": str(e)}, sort_keys=True))
        return 2
    body=json.dumps(out, indent=2, sort_keys=True, allow_nan=False)+"\n"
    if a.output:
        a.output.write_text(body)
    print(body, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
