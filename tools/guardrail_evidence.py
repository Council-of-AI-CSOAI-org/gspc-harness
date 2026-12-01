"""Read-only NeMo/TrustyAI evidence candidate adapter (no safety enforcement).
No model call, keys, signing, logs of content, network access or authority grants.
"""
from __future__ import annotations
import argparse
import hashlib
import hmac
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "csoai.guardrail-decision.v0.1"
RE_HEX = re.compile(r"^[0-9a-f]{64}$")
RE_ID = re.compile(r"^[A-Za-z0-9_./:-]{1,96}$")
NEMO_INTERNAL_ERROR = "I'm sorry, an internal error has occurred."
STAGES = ("input", "output", "tool_call", "tool_result")


class EvidenceError(ValueError):
    """Input failure; always hold, never silently allow."""


def canonical(value):
    """Stable local JSON profile; NOT a substitute for the Council signing canonicalizer."""
    try:
        return json.dumps(value, sort_keys=True, ensure_ascii=False,
                          separators=(",", ":"), allow_nan=False).encode("utf-8")
    except (TypeError, ValueError, OverflowError) as exc:
        raise EvidenceError("non-canonical JSON value") from exc


def digest(value):
    return hashlib.sha256(value).hexdigest()


def checked_hex(value, key):
    if not isinstance(value, str) or not RE_HEX.fullmatch(value):
        raise EvidenceError(key + ": expected lowercase SHA-256 hex")
    return value


def checked_id(value, key):
    if not isinstance(value, str) or not RE_ID.fullmatch(value):
        raise EvidenceError(key + ": invalid identifier")
    return value


def utc_timestamp(value):
    if not isinstance(value, str) or not value.endswith("Z"):
        raise EvidenceError("observed_at must be explicitly UTC with Z suffix")
    try:
        d = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise EvidenceError("invalid observed_at") from exc
    if d.tzinfo != timezone.utc:
        raise EvidenceError("non-UTC observed_at")
    return d.isoformat(timespec="microseconds").replace("+00:00", "Z")


def nemo_observation(data):
    """NVIDIA 0.25 /v1/checks; never copy content or free-text reason to receipt."""
    if not isinstance(data, dict):
        raise EvidenceError("NeMo response must be an object")
    status = data.get("status")
    if status not in ("passed", "modified", "blocked"):
        raise EvidenceError("unrecognized NeMo status")
    violations = data.get("tool_violations") or []
    if not isinstance(violations, list):
        raise EvidenceError("tool_violations must be an array")
    names = []
    for v in violations:
        if not isinstance(v, dict):
            raise EvidenceError("malformed tool violation")
        names.append(checked_id(v.get("violation_type"), "violation_type"))
    if violations and status != "blocked":
        raise EvidenceError("tool violation conflicts with status")
    outcome = {"passed": "ALLOW", "modified": "TRANSFORM", "blocked": "BLOCK"}[status]
    if status == "blocked" and data.get("content") == NEMO_INTERNAL_ERROR:
        outcome = "ERROR"
    rail = data.get("rail")
    # Rail names and reasons can leak information; only include safe short identifiers.
    safe_rail = rail if isinstance(rail, str) and RE_ID.fullmatch(rail) else None
    return {
        "outcome": outcome, "source_status": status,
        "rail_id": safe_rail, "tool_violation_count": len(violations),
        "tool_violation_types": sorted(names)
    }


def trustyai_observation(data, *, detector_ids, threshold, http_status):
    """FMS Guardrails /api/v2/text/detection/content only; detection != enforcement."""
    if not isinstance(data, dict) or not isinstance(data.get("detections"), list):
        raise EvidenceError("missing TrustyAI detections")
    if type(http_status) is not int or http_status != 200:
        raise EvidenceError("non-200 source transport")
    if type(threshold) not in (int, float) or not 0 <= threshold <= 1:
        raise EvidenceError("invalid policy threshold")
    allowed = {checked_id(x, "detector_id") for x in detector_ids}
    if not allowed or len(allowed) != len(detector_ids):
        raise EvidenceError("detector list missing or duplicated")
    seen, over = set(), 0
    for item in data["detections"]:
        if not isinstance(item, dict):
            raise EvidenceError("malformed detection")
        did = checked_id(item.get("detector_id"), "response_detector_id")
        if did not in allowed:
            raise EvidenceError("unpinned detector in response")
        score = item.get("score")
        if type(score) not in (float, int) or not 0 <= score <= 1:
            raise EvidenceError("invalid detector score")
        over += score >= threshold
        seen.add(did)
    return {
        "outcome": "BLOCK" if over else "HOLD", "source_status": "detection_response",
        "detector_ids_configured": sorted(allowed),
        "detector_ids_reporting": sorted(seen),
        "detector_hits": len(data["detections"]), "hits_over_threshold": over,
        "threshold": float(threshold), "http_status": http_status,
        "source_note": "standalone detection only; below-threshold is HOLD without enforcement evidence"
    }


def make_candidate(observation, *, provider, provider_version, policy_id,
                   policy_sha256, request_sha256, observed_at, stage, fixture):
    if provider not in ("nemo", "trustyai") or stage not in STAGES:
        raise EvidenceError("unknown provider or rail stage")
    if type(fixture) is not bool:
        raise EvidenceError("fixture flag must be boolean")
    if not isinstance(observation, dict) or observation.get("outcome") not in (
        "ALLOW", "BLOCK", "TRANSFORM", "HOLD", "ERROR"
    ):
        raise EvidenceError("invalid provider observation")
    nemo_keys = {"outcome", "source_status", "rail_id", "tool_violation_count",
                 "tool_violation_types"}
    trustyai_keys = {"outcome", "source_status", "detector_ids_configured",
                     "detector_ids_reporting", "detector_hits", "hits_over_threshold",
                     "threshold", "http_status", "source_note"}
    allowed = nemo_keys if provider == "nemo" else trustyai_keys
    if set(observation) != allowed:
        raise EvidenceError("unexpected observation fields; raw content prohibited")
    rec = {
        "schema": SCHEMA,
        "provider": provider, "provider_version": checked_id(provider_version, "version"),
        "policy_id": checked_id(policy_id, "policy_id"),
        "policy_sha256": checked_hex(policy_sha256, "policy_sha256"),
        "request_sha256": checked_hex(request_sha256, "request_sha256"),
        "observed_at": utc_timestamp(observed_at),
        "stage": stage, "fixture": fixture,
        "decision": observation["outcome"], "provider_observation": observation,
        "human_approval": "NOT_OBTAINED", "authorised_for_action": False,
        "execution_witness": "NOT_OBSERVED", "independent_receiver": "NOT_RUN",
        "cryptographic_status": "UNSIGNED_CANDIDATE",
        "limitations": ["provider verdict is not ground truth",
                        "digest is not an issuer signature",
                        "no verified human authority or external acceptance"],
    }
    return {"candidate": rec, "candidate_sha256": digest(canonical(rec))}


def verify_candidate(envelope):
    """Only checks content integrity and authority-denial invariants."""
    if not isinstance(envelope, dict) or set(envelope) != {"candidate", "candidate_sha256"}:
        raise EvidenceError("invalid envelope")
    rec = envelope["candidate"]
    if not isinstance(rec, dict) or rec.get("schema") != SCHEMA:
        raise EvidenceError("unsupported schema")
    if rec.get("cryptographic_status") != "UNSIGNED_CANDIDATE":
        raise EvidenceError("false signature claim")
    if rec.get("authorised_for_action") is not False:
        raise EvidenceError("unsigned candidate cannot authorise execution")
    if rec.get("independent_receiver") != "NOT_RUN":
        raise EvidenceError("false receiver acceptance")
    claimed = checked_hex(envelope["candidate_sha256"], "candidate_sha256")
    if not hmac.compare_digest(digest(canonical(rec)), claimed):
        raise EvidenceError("content digest mismatch")
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify")
    parser.add_argument("--provider", choices=("nemo", "trustyai"))
    parser.add_argument("--input-json", type=Path)
    parser.add_argument("--policy-id")
    parser.add_argument("--policy-sha256")
    parser.add_argument("--request-sha256")
    parser.add_argument("--provider-version")
    parser.add_argument("--observed-at")
    parser.add_argument("--stage", choices=STAGES, default="input")
    parser.add_argument("--fixture", action="store_true")
    parser.add_argument("--detector-id", action="append", default=[])
    parser.add_argument("--threshold", type=float)
    parser.add_argument("--http-status", type=int)
    args = parser.parse_args(argv)
    try:
        if args.verify:
            verify_candidate(json.loads(Path(args.verify).read_text("utf-8")))
            print("INTEGRITY_OK_ONLY; UNSIGNED; NO_EXECUTION_AUTHORITY")
            return 0
        required = ("provider", "input_json", "policy_id", "policy_sha256",
                    "request_sha256", "provider_version", "observed_at")
        missing = [x for x in required if getattr(args, x) is None]
        if missing:
            parser.error("missing: " + ", ".join(missing))
        data = json.loads(args.input_json.read_text("utf-8"))
        if args.provider == "nemo":
            ob = nemo_observation(data)
        else:
            if args.threshold is None or args.http_status is None:
                parser.error("TrustyAI requires --threshold and --http-status")
            ob = trustyai_observation(
                data, detector_ids=tuple(args.detector_id),
                threshold=args.threshold, http_status=args.http_status)
        env = make_candidate(
            ob, provider=args.provider, provider_version=args.provider_version,
            policy_id=args.policy_id, policy_sha256=args.policy_sha256,
            request_sha256=args.request_sha256, observed_at=args.observed_at,
            stage=args.stage, fixture=args.fixture)
    except (EvidenceError, OSError, json.JSONDecodeError) as exc:
        print("HOLD: " + str(exc), file=sys.stderr)
        return 2
    print(json.dumps(env, sort_keys=True, separators=(",", ":"), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
