"""Independently verify archived Council corrections content/Ed25519 attestation.

Verifies public content bytes, detached attestation and public key retrieved
from the separate Council did:web origin. This DOES NOT prove append-only
storage, event temporal completeness, human approval, external witness or
an authorised successor root ceremony.
"""
from __future__ import annotations
import argparse
import base64
import hashlib
import json
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

SCHEMA = "csoai.corrections-independent-verification/0.1"
STRIPPED = ("signature", "signature_state", "signature_check",
            "correction_latency", "note", "fix_requires")
DID_ID = "did:web:csoai.org"
DID_KEY = DID_ID + "#board-attestation-1"


class CorrectionError(ValueError):
    pass


def legacy_canonical(value):
    """Exact published 2026 corrections rule: NOT RFC 8785 canonical JSON."""
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=True, allow_nan=False).encode("utf-8")
    except (TypeError, ValueError) as e:
        raise CorrectionError("invalid canonical source") from e


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def verify(corrections: dict, did: dict) -> dict:
    if not isinstance(corrections, dict) or corrections.get("schema") != "csoai.corrections/0.1":
        raise CorrectionError("unsupported corrections format")
    if not isinstance(did, dict) or did.get("id") != DID_ID:
        raise CorrectionError("did:web source identity mismatch")
    entries = corrections.get("corrections")
    if not isinstance(entries, list) or not entries:
        raise CorrectionError("empty correction list")
    ids = [x.get("id") for x in entries if isinstance(x, dict)]
    if (len(ids) != len(entries) or len(set(ids)) != len(entries)
        or any(not isinstance(v, str) or not v for v in ids)):
        raise CorrectionError("correction ID coverage inconsistent")
    signed = corrections.get("signature")
    if not isinstance(signed, dict):
        raise CorrectionError("signed attestation missing")
    attestation = signed.get("attestation")
    if not isinstance(attestation, dict) or attestation.get("schema") != "csoai.corrections-attestation/0.1":
        raise CorrectionError("attestation schema mismatch")
    if (attestation.get("artifact") != "csoai.corrections/0.1"
        or attestation.get("entries") != len(entries)
        or attestation.get("latest_entry_id") not in ids):
        raise CorrectionError("signed corrections count or head invalid")
    if signed.get("did") != DID_KEY:
        raise CorrectionError("signed DID reference mismatch")
    bare = {k:v for k,v in corrections.items() if k not in STRIPPED}
    body = legacy_canonical(bare)
    content_id = digest(body)
    if (content_id != attestation.get("content_id")
        or content_id != signed.get("id")
        or attestation.get("ledger_canonical_bytes") != len(body)):
        raise CorrectionError("body digest not bound to detached signed attestation")
    methods = did.get("verificationMethod")
    if not isinstance(methods, list):
        raise CorrectionError("no DID methods")
    relevant = [v for v in methods if isinstance(v, dict) and v.get("id") == DID_KEY]
    if len(relevant) != 1:
        raise CorrectionError("DID key not uniquely identified")
    vm = relevant[0]
    jwk = vm.get("publicKeyJwk")
    if not isinstance(jwk, dict) or jwk.get("kty") != "OKP" or jwk.get("crv") != "Ed25519":
        raise CorrectionError("DID not Ed25519 JWK")
    x = jwk.get("x")
    if not isinstance(x, str):
        raise CorrectionError("JWK x missing")
    try:
        keybytes = base64.urlsafe_b64decode(x + "="*((-len(x))%4))
        if len(keybytes) != 32 or signed.get("signer") != keybytes.hex():
            raise CorrectionError("signature signer differs from DID JWK")
        signature = bytes.fromhex(signed["signature"])
        if len(signature) != 64:
            raise CorrectionError("wrong Ed25519 signature length")
        Ed25519PublicKey.from_public_bytes(keybytes).verify(
            signature, legacy_canonical(attestation))
    except (ValueError, KeyError, InvalidSignature) as exc:
        raise CorrectionError("independent Ed25519 signature verification failed") from exc
    declared = corrections.get("policy")
    if not isinstance(declared, str):
        raise CorrectionError("missing policy statement")
    append_only = "NOT_CLAIMED_BY_SOURCE" if (
        "No append-only storage property is claimed." in declared
    ) else "UNKNOWN_NOT_PROVEN"
    # Dynamic wrapper checks and latency metadata are NOT part of the signed body.
    latency = corrections.get("correction_latency", {})
    return {
        "schema": SCHEMA,
        "status": "PASS_INDEPENDENT_BODY_AND_DID_SIGNATURE",
        "correction_count": len(entries),
        "signed_canonical_body_bytes": len(body),
        "signed_canonical_body_sha256": content_id,
        "signature_attestation_sha256": digest(legacy_canonical(attestation)),
        "signer_did": signed["did"],
        "did_public_key_hex": keybytes.hex(),
        "signature_verified_with_independently_retrieved_did": True,
        "attestation_signed_at": attestation.get("signed_at"),
        "public_wrapper_signature_status": "SELF_REPORTED_NOT_USED_FOR_VERDICT",
        "unsigned_wrapper_fields": list(STRIPPED),
        "latency_metadata_signed": False,
        "latency_unsigned_observation": {
            k:latency.get(k) for k in ("exact","upper_bound","unmeasured")
        } if isinstance(latency, dict) else None,
        "append_only_storage": append_only,
        "human_approval_for_this_new_study": "NOT_OBTAINED",
        "new_root_ceremony": "NOT_RUN",
        "newly_signed_capsule": "NOT_ISSUED",
        "outside_recipient_acknowledgment": "NOT_OBSERVED",
        "limits": "This proves a scoped signature/body binding; no longitudinal non-equivocation, independently witnessed append-only log, claim truth or legal compliance.",
    }


def read_archive(directory: Path) -> dict:
    record = json.loads((directory / "source_acquisition.json").read_text("utf-8"))
    if record.get("schema") != "csoai.corrections-source-acquisition/0.1":
        raise CorrectionError("acquisition record missing")
    raw_c = (directory / "corrections.json").read_bytes()
    raw_d = (directory / "did.json").read_bytes()
    for name, raw in (("corrections.json", raw_c), ("did.json", raw_d)):
        v = record["sources"][name]
        if (v.get("http_status") != 200
            or v.get("source_bytes") != len(raw)
            or v.get("source_sha256") != digest(raw)):
            raise CorrectionError("source acquisition bytes mismatch")
    result = verify(json.loads(raw_c), json.loads(raw_d))
    result["retrieval"] = {
        "corrections_body_sha256": digest(raw_c),
        "did_source_sha256": digest(raw_d),
        "corrections_observed_at_utc": record["sources"]["corrections.json"]["observed_at_utc"],
        "did_observed_at_utc": record["sources"]["did.json"]["observed_at_utc"],
    }
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("--output", type=Path)
    a = p.parse_args(argv)
    try:
        result = read_archive(a.directory)
    except (CorrectionError, OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "HOLD_CORRECTION_ATTESTATION", "reason": str(exc)}))
        return 2
    text = json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if a.output:
        a.output.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
