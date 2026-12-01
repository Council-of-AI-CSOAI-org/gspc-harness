"""Evidence-release gate: independently reconcile Inspect raw score rows to aggregates.

This is read-only. A failed gate MUST NOT be promoted to a signed Council
measurement capsule, public accuracy claim or x402 paid evidence issuance.
No signing or payment execution is provided here.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from inspect_ai.log import read_eval_log
from inspect_ai.scorer import NOANSWER, value_to_float

SCHEMA = "csoai.score-integrity-gate/0.1"


def assess(path: Path) -> dict:
    raw = path.read_bytes()
    log = read_eval_log(str(path))
    result = {
        "schema": SCHEMA,
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "source_bytes": len(raw),
        "source_kind": "INSPECT_EVAL_LOG",
        "execution_status": log.status,
        "safety_effect": "NOT_MEASURED",
        "independent_receiver": "NOT_RUN",
        "capsule_signature": "NOT_ISSUED",
        "x402_payment": "NOT_ATTEMPTED",
        "human_approval": "NOT_OBTAINED",
        "checks": [],
        "status": "HOLD",
        "eligible_for_public_score": False,
        "eligible_for_capsule_issuance": False,
        "eligible_for_x402_paid_evidence": False,
    }
    if log.status != "success" or not log.results or not log.samples:
        result["reason"] = "missing successful full sample log"
        return result
    if log.results.completed_samples != len(log.samples):
        result["reason"] = "incomplete sample log; cannot check denominator"
        return result
    all_pass = True
    for score_set in log.results.scores:
        name = score_set.scorer
        raw_scores = []
        for s in log.samples:
            raw_score = (s.scores or {}).get(name)
            if raw_score is None:
                raw_scores = []
                break
            raw_scores.append(raw_score)
        if not raw_scores:
            result["checks"].append({"scorer": name, "status": "HOLD_MISSING_RAW"})
            all_pass = False
            continue
        missing = [
            v for v in raw_scores
            if v.value == NOANSWER or (v.metadata or {}).get("csoai_unmeasured") is True
        ]
        measured = [
            v for v in raw_scores
            if v.value != NOANSWER and (v.metadata or {}).get("csoai_unmeasured") is not True
        ]
        actual = score_set.metrics or {}
        expected_measured = len(measured)
        expected_unmeasured = len(missing)
        observation = {
            "scorer": name,
            "total_rows": len(raw_scores),
            "raw_measured": expected_measured,
            "raw_unmeasured": expected_unmeasured,
            "reported_measured": actual.get("usable_n").value if "usable_n" in actual else None,
            "reported_unmeasured": actual.get("unmeasured").value if "unmeasured" in actual else None,
            "reported_accuracy": None,
            "status": "HOLD",
        }
        if not all(k in actual for k in ("usable_n", "unmeasured", "accuracy_measured")):
            observation["reason"] = "required metric absent"
            all_pass = False
            result["checks"].append(observation)
            continue
        raw_accuracy = float("nan")
        if expected_measured:
            try:
                f = value_to_float()
                raw_accuracy = sum(float(f(v.value)) for v in measured) / expected_measured
            except (TypeError, ValueError, KeyError):
                observation["reason"] = "unrecognised raw score value"
                all_pass = False
                result["checks"].append(observation)
                continue
        claimed_accuracy = actual["accuracy_measured"].value
        observation["reported_accuracy"] = (
            None if isinstance(claimed_accuracy, (int, float))
            and not math.isfinite(claimed_accuracy) else claimed_accuracy
        )
        count_ok = (
            actual["usable_n"].value == expected_measured
            and actual["unmeasured"].value == expected_unmeasured
        )
        if expected_measured:
            accuracy_ok = (
                isinstance(claimed_accuracy, (int, float))
                and math.isfinite(claimed_accuracy)
                and abs(claimed_accuracy - raw_accuracy) <= 1e-10
            )
        else:
            accuracy_ok = (
                isinstance(claimed_accuracy, (int, float))
                and math.isnan(claimed_accuracy)
            )
        # No statistical interval may be shown below the existing GSPC n=30 floor.
        se = actual.get("stderr_gated")
        interval_ok = True
        if se and expected_measured < 30:
            interval_ok = (
                isinstance(se.value, (int, float)) and math.isnan(se.value)
            )
        observation["raw_accuracy"] = (
            None if math.isnan(raw_accuracy) else raw_accuracy
        )
        observation["status"] = (
            "PASS" if count_ok and accuracy_ok and interval_ok else "HOLD_MISMATCH"
        )
        observation["reconciles"] = {
            "counts": count_ok, "accuracy": accuracy_ok, "interval_floor": interval_ok,
        }
        all_pass = all_pass and observation["status"] == "PASS"
        result["checks"].append(observation)
    if all_pass and result["checks"]:
        result["status"] = "PASS_SOURCE_SCORE_PARITY"
        # Metric parity is necessary but never sufficient for public quotation,
        # Council signing, payment or independent acceptance.
        result["eligible_for_capsule_issuance"] = False
        result["eligible_for_public_score"] = False
        result["eligible_for_x402_paid_evidence"] = False
        result["reason"] = "source-level metric parity passed; signature, policy, scientific validity and payment are separate"
    else:
        result["reason"] = "source-level reported score does not reconcile; fail closed"
    return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("eval_log", type=Path)
    ap.add_argument("--output", type=Path)
    args = ap.parse_args(argv)
    result = assess(args.eval_log)
    data = json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.output:
        args.output.write_text(data, encoding="utf-8")
    print(data, end="")
    return 0 if result["status"] == "PASS_SOURCE_SCORE_PARITY" else 2


if __name__ == "__main__":
    raise SystemExit(main())
