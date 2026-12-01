"""WG-style human authority preflight and append-only correction ledger.

Cryptographic Ed25519 verification uses TEST identities only until real human
identity registration and authorisation are independently provisioned.
NO Council root signing, production authority, payments, or live stop action.
"""
from __future__ import annotations
import base64
import hashlib
import json
from datetime import datetime, timezone

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

ROLES = ("domain_reviewer", "safety_reviewer")
VALID_ACTIONS = {"PROPOSE_CORRECTION", "REMEASURE_AFTER_REVIEW", "REQUEST_ROOT_REVIEW"}
LEDGER_TYPES = {"DETECTED", "REVIEW_REQUESTED", "TEST_SIGNATURES_VERIFIED",
                "CORRECTION_PROPOSED", "CORRECTION_REJECTED"}
GENESIS = "0" * 64


class AuthorityError(ValueError):
    pass


def canonical(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def timestamp(t):
    if not isinstance(t, str) or not t.endswith("Z"):
        raise AuthorityError("UTC timestamp required")
    try:
        d = datetime.fromisoformat(t.replace("Z", "+00:00"))
    except ValueError as exc:
        raise AuthorityError("invalid timestamp") from exc
    if d.tzinfo != timezone.utc:
        raise AuthorityError("not UTC")
    return d


def request(reviewed_observation_sha: str, *, proposer: str, charter_sha: str,
            expires_at: str, action: str) -> dict:
    if action not in VALID_ACTIONS:
        raise AuthorityError("invalid requested action")
    if not isinstance(proposer, str) or not proposer.strip():
        raise AuthorityError("proposer identity missing")
    for s in (reviewed_observation_sha, charter_sha):
        if not isinstance(s, str) or len(s) != 64 or any(c not in "0123456789abcdef" for c in s):
            raise AuthorityError("content digest missing")
    timestamp(expires_at)
    return {
        "schema": "csoai.wg-human-review-request/0.1",
        "observation_sha256": reviewed_observation_sha,
        "charter_snapshot_sha256": charter_sha,
        "proposer": proposer,
        "requested_action": action,
        "expires_at": expires_at,
        "decision_scope": "ONE_ARTIFACT_CORRECTION_ONLY",
        "real_human_identity_verified": False,
        "council_root_ceremony": "NOT_RUN",
    }


def verify_votes(review_request: dict, votes: list, registry: dict, *, at: str) -> dict:
    """Verify *synthetic* key signatures; no identity provider -> NO live approval."""
    if review_request.get("schema") != "csoai.wg-human-review-request/0.1":
        raise AuthorityError("invalid review request")
    if timestamp(at) >= timestamp(review_request["expires_at"]):
        raise AuthorityError("approval request expired")
    if not isinstance(votes, list) or not isinstance(registry, dict):
        raise AuthorityError("approval votes and registry required")
    signed = canonical(review_request)
    roles = set()
    identities = set()
    valid = []
    for vote in votes:
        if not isinstance(vote, dict) or set(vote) != {"key_id", "signature_b64", "decision"}:
            raise AuthorityError("malformed vote")
        if vote["decision"] != "APPROVE_CORRECTION":
            raise AuthorityError("unrecognised vote decision")
        row = registry.get(vote["key_id"])
        if not isinstance(row, dict):
            raise AuthorityError("unknown key")
        if row.get("assurance") != "SYNTHETIC_TEST_ONLY":
            raise AuthorityError("real identity assurance not provisioned by this module")
        role = row.get("role")
        identity = row.get("actor")
        if (role not in ROLES or not isinstance(identity, str)
            or not identity or identity == review_request.get("proposer")
            or identity in identities or role in roles):
            raise AuthorityError("role separation or proposer-recusal failed")
        try:
            sig = base64.b64decode(vote["signature_b64"], validate=True)
            key = Ed25519PublicKey.from_public_bytes(
                base64.b64decode(row["public_key_b64"], validate=True)
            )
            key.verify(sig, signed)
        except (ValueError, InvalidSignature, KeyError) as exc:
            raise AuthorityError("invalid Ed25519 signature") from exc
        identities.add(identity)
        roles.add(role)
        valid.append({"role": role, "key_id": vote["key_id"],
                      "identity_assurance": "SYNTHETIC_TEST_ONLY"})
    if set(ROLES) != roles:
        return {"status": "HOLD_MISSING_DISTINCT_ROLES", "verified_votes": valid,
                "human_approval": "NOT_OBTAINED", "root_ceremony": "NOT_RUN",
                "production_release": False}
    return {
        "status": "PASS_TEST_SIGNATURE_QUORUM_ONLY",
        "verified_votes": sorted(valid, key=lambda x: x["role"]),
        "real_human_identity": "NOT_VERIFIED",
        "human_approval": "NOT_OBTAINED",
        "root_ceremony": "NOT_RUN",
        "production_release": False,
        "policy_basis": "WG role separation test; real charter authority and human identity are external gates",
    }


def ledger_append(prior: list, *, event_type: str, observation_sha: str,
                  event_time: str, note: str) -> list:
    validate_ledger(prior)
    if event_type not in LEDGER_TYPES:
        raise AuthorityError("unsupported ledger transition")
    if (not isinstance(observation_sha, str) or len(observation_sha) != 64
        or any(c not in "0123456789abcdef" for c in observation_sha)):
        raise AuthorityError("missing source observation digest")
    if not isinstance(note, str) or len(note) > 280:
        raise AuthorityError("note too large")
    timestamp(event_time)
    prev = prior[-1]["event_sha256"] if prior else GENESIS
    body = {
        "schema": "csoai.correction-event-candidate/0.1",
        "seq": len(prior),
        "previous_sha256": prev,
        "type": event_type,
        "observation_sha256": observation_sha,
        "event_time": event_time,
        "note": note,
        "human_approval": "NOT_OBTAINED",
        "issuer_signature": "NOT_ISSUED",
        "fixture": True,
    }
    return [*prior, {"event": body, "event_sha256": sha(canonical(body))}]


def validate_ledger(events: list) -> bool:
    if not isinstance(events, list):
        raise AuthorityError("ledger must be a list")
    last = GENESIS
    last_time = None
    previous_type = None
    allowed = {
        None: {"DETECTED"},
        "DETECTED": {"REVIEW_REQUESTED"},
        "REVIEW_REQUESTED": {"TEST_SIGNATURES_VERIFIED", "CORRECTION_REJECTED"},
        "TEST_SIGNATURES_VERIFIED": {"CORRECTION_PROPOSED", "CORRECTION_REJECTED"},
        "CORRECTION_PROPOSED": {"REVIEW_REQUESTED"},
        "CORRECTION_REJECTED": {"REVIEW_REQUESTED"},
    }
    for i, wrap in enumerate(events):
        if not isinstance(wrap, dict) or set(wrap) != {"event", "event_sha256"}:
            raise AuthorityError("malformed ledger event")
        e = wrap["event"]
        if (not isinstance(e, dict) or e.get("seq") != i
            or e.get("schema") != "csoai.correction-event-candidate/0.1"
            or e.get("previous_sha256") != last
            or e.get("type") not in LEDGER_TYPES
            or e.get("human_approval") != "NOT_OBTAINED"
            or e.get("issuer_signature") != "NOT_ISSUED"
            or e.get("fixture") is not True):
            raise AuthorityError("correction event chain/authority mismatch")
        event_time = timestamp(e.get("event_time"))
        if last_time is not None and event_time <= last_time:
            raise AuthorityError("nonmonotonic correction event time")
        if e["type"] not in allowed[previous_type]:
            raise AuthorityError("illegal correction event transition")
        if wrap["event_sha256"] != sha(canonical(e)):
            raise AuthorityError("correction event was edited")
        last = wrap["event_sha256"]
        last_time = event_time
        previous_type = e["type"]
    return True
