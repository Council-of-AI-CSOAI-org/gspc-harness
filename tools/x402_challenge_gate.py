"""Read-only x402 v2 challenge parity verifier for archived HTTP 402 responses.

Checks common payment semantics in the compact PAYMENT-REQUIRED header and the
extended response JSON. Neither 402 nor a zero quote proves settlement, revenue,
paid delivery, receipt acceptance, Council signing or human approval.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
from pathlib import Path

RE_ATOMIC = re.compile(r"^(0|[1-9][0-9]*)$")
REQUIREMENT_KEYS = (
    "scheme", "network", "amount", "asset", "payTo",
    "maxTimeoutSeconds", "extra",
)
CORE_TOP = ("x402Version", "resource")


class ChallengeError(ValueError):
    """Hold mismatched, malformed or ungrounded payment challenges."""


def check(header: dict, body: dict, status: int) -> dict:
    if type(status) is not int or status != 402:
        raise ChallengeError("actual HTTP status must be 402")
    if not isinstance(header, dict) or not isinstance(body, dict):
        raise ChallengeError("header and body must be parsed objects")
    for key in CORE_TOP:
        if header.get(key) != body.get(key):
            raise ChallengeError("header/body resource or version mismatch")
    if type(header.get("x402Version")) is not int or header["x402Version"] != 2:
        raise ChallengeError("only x402 v2 accepted by this scoped study")
    accept_h, accept_b = header.get("accepts"), body.get("accepts")
    if not isinstance(accept_h, list) or not isinstance(accept_b, list):
        raise ChallengeError("accepts arrays required")
    if not accept_h or len(accept_h) != len(accept_b):
        raise ChallengeError("accepts count mismatch")
    resource = body.get("resource")
    if not isinstance(resource, dict) or not isinstance(resource.get("url"), str):
        raise ChallengeError("resource URL missing")
    observations = []
    for i, (h, b) in enumerate(zip(accept_h, accept_b)):
        if not isinstance(h, dict) or not isinstance(b, dict):
            raise ChallengeError("malformed accepts entry")
        if any(key not in h or key not in b or h[key] != b[key]
               for key in REQUIREMENT_KEYS):
            raise ChallengeError("payment requirement mismatch at accepts[" + str(i) + "]")
        if h["scheme"] != "exact" or h["network"] != "eip155:8453":
            raise ChallengeError("unexpected scheme/network for Council Base experiment")
        if not isinstance(h["amount"], str) or not RE_ATOMIC.fullmatch(h["amount"]):
            raise ChallengeError("noncanonical atomic amount")
        if not isinstance(h["asset"], str) or not h["asset"]:
            raise ChallengeError("asset identifier missing")
        if not isinstance(h["payTo"], str) or not h["payTo"]:
            raise ChallengeError("payment recipient missing")
        if (type(h["maxTimeoutSeconds"]) is not int
                or not 0 < h["maxTimeoutSeconds"] <= 86400):
            raise ChallengeError("invalid timeout")
        if b.get("resource") != resource["url"]:
            raise ChallengeError("body accepts.resource mismatches quoted resource")
        if b.get("maxAmountRequired") != h["amount"]:
            raise ChallengeError("body maxAmountRequired contradicts payment header")
        pricing = b.get("csoai_pricing")
        if not isinstance(pricing, dict) or pricing.get("offered_amount_atomic") != h["amount"]:
            raise ChallengeError("offered product price contradicts actual challenge")
        observations.append({
            "amount_atomic": h["amount"],
            "scheme": h["scheme"],
            "network": h["network"],
            "provider_product": pricing.get("product_id"),
        })
    extensions_h, extensions_b = header.get("extensions"), body.get("extensions")
    if not isinstance(extensions_h, dict) or not isinstance(extensions_b, dict):
        raise ChallengeError("missing extensions")
    if extensions_h.get("bazaar") != extensions_b.get("bazaar"):
        raise ChallengeError("bazaar discovery extension mismatch")
    # Expanded response may include additional source-qualified schema metadata.
    for name, ext in extensions_h.items():
        if name != "offer-receipt":
            continue
        b = extensions_b.get(name)
        if not isinstance(ext, dict) or not isinstance(b, dict):
            raise ChallengeError("offer-receipt missing")
        if ext.get("info") != b.get("info"):
            raise ChallengeError("offer-receipt material mismatch")
    return {
        "status": "PASS_CHALLENGE_PARITY",
        "resource": resource["url"],
        "x402_version": 2,
        "requirements": observations,
        "semantic_note": "header is intentionally compact; response body includes extended product metadata",
        "payment_settlement": "NOT_ATTEMPTED",
        "delivered_artifact": "NOT_OBSERVED",
        "recipient_acknowledgement": "NOT_OBSERVED",
        "capsule_issuer_signature": "NOT_VERIFIED",
        "independent_verification": "NOT_RUN",
        "human_approval": "NOT_OBTAINED",
        "paid_customer_claim": False,
    }


def assess(directory: Path, stem: str, manifest: dict) -> dict:
    observations = manifest.get("observations")
    if not isinstance(observations, list):
        raise ChallengeError("acquisition record missing observations")
    matches = [r for r in observations if r.get("resource") == stem]
    if len(matches) != 1:
        raise ChallengeError("missing/ambiguous acquisition record")
    item = matches[0]
    header_bytes = (directory / (stem + ".header.json")).read_bytes()
    body_bytes = (directory / (stem + ".body.json")).read_bytes()
    if hashlib.sha256(header_bytes).hexdigest() != item.get("header_sha256"):
        raise ChallengeError("archived header SHA-256 mismatch")
    if hashlib.sha256(body_bytes).hexdigest() != item.get("body_sha256"):
        raise ChallengeError("archived body SHA-256 mismatch")
    if item.get("payment_required_header_present") is not True:
        raise ChallengeError("observed PAYMENT-REQUIRED header not established")
    result = check(
        json.loads(header_bytes), json.loads(body_bytes), item.get("status")
    )
    result["observed_at_utc"] = item.get("observed_at_utc")
    result["header_sha256"] = item["header_sha256"]
    result["body_sha256"] = item["body_sha256"]
    return result


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("acquisition_dir", type=Path)
    p.add_argument("stem", choices=("proof", "free-door"))
    p.add_argument("--output", type=Path)
    args = p.parse_args(argv)
    try:
        manifest = json.loads((args.acquisition_dir / "acquisition.json").read_text())
        result = assess(args.acquisition_dir, args.stem, manifest)
        code = 0
    except (ChallengeError, OSError, ValueError, json.JSONDecodeError) as exc:
        result = {"status": "HOLD_MISMATCH", "reason": str(exc),
                  "payment_settlement": "NOT_ATTEMPTED",
                  "paid_customer_claim": False}
        code = 2
    txt = json.dumps(result, sort_keys=True, indent=2) + "\n"
    if args.output:
        args.output.write_text(txt)
    print(txt, end="")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
