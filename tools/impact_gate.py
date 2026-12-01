"""Read-only source-change-to-control impact decision reference.

Consumes a verified *content-integrity-only* threat source comparison and a
human-reviewed mapping. Proposes review, never grants authority or starts a
model/cloud command. No network access, payment, signing or mutation.
"""
from __future__ import annotations
import argparse
import json
import re
import sys
from pathlib import Path

import threat_source_replay as source

HEX = re.compile(r"^[a-f0-9]{64}$")
ID = re.compile(r"^[a-zA-Z0-9_./:-]{1,128}$")
CVE = re.compile(r"^CVE-[0-9]{4}-[0-9]{4,19}$")


class ImpactError(ValueError):
    pass


def evaluate(measurement_envelope, mapping):
    if not source.verify(measurement_envelope):
        raise ImpactError("source measurement digest failed")
    if not isinstance(mapping, dict) or mapping.get("schema") != "csoai.source-control-map/0.1":
        raise ImpactError("mapping schema missing")
    if mapping.get("fixture") is not True:
        raise ImpactError("only explicitly synthetic mapping fixtures accepted; real approval not implemented")
    controls = mapping.get("controls")
    if not isinstance(controls, list) or not controls:
        raise ImpactError("empty control map; cannot assert coverage")
    by_cve = measurement_envelope["measurement"]["cisa_source_drift"]
    changed = set(by_cve["added_cves"] + by_cve["modified_cves"] + by_cve["removed_cves"])
    new_only = set(by_cve["added_cves"])
    removed = set(by_cve["removed_cves"])
    known_sources = set(by_cve["before_cves"]) | set(by_cve["after_cves"])
    results = []
    seen = set()
    for c in controls:
        if not isinstance(c, dict) or set(c) != {"control_id", "source_cves", "owner",
                                                 "policy_sha256", "mapping_approved"}:
            raise ImpactError("malformed control map row")
        cid = c["control_id"]
        if not isinstance(cid, str) or not ID.fullmatch(cid) or cid in seen:
            raise ImpactError("invalid/duplicate control ID")
        seen.add(cid)
        ids = c["source_cves"]
        if not isinstance(ids, list) or not ids or any(not isinstance(x, str) or not CVE.fullmatch(x) for x in ids):
            raise ImpactError("mapping must reference concrete CVEs")
        if len(set(ids)) != len(ids):
            raise ImpactError("duplicate mapped CVE")
        if not isinstance(c["owner"], str) or not c["owner"].strip():
            raise ImpactError("named owner required")
        if not isinstance(c["policy_sha256"], str) or not HEX.fullmatch(c["policy_sha256"]):
            raise ImpactError("policy digest required")
        if type(c["mapping_approved"]) is not bool:
            raise ImpactError("approval flag not explicit")
        touched = sorted(set(ids) & changed)
        unknown_refs = sorted(set(ids) - known_sources)
        if not c["mapping_approved"]:
            status = "HOLD_UNAPPROVED_MAPPING"
        elif unknown_refs:
            status = "HOLD_UNKNOWN_SOURCE_REFERENCE"
        elif touched:
            status = "REVIEW_REQUIRED"
        else:
            status = "NO_NEW_SOURCE_CHANGE_RECORDED"
        results.append({
            "control_id": cid,
            "mapped_cves": sorted(ids),
            "changed_cves": touched,
            "unknown_source_cves": unknown_refs,
            "newly_added_cves": sorted(set(ids) & new_only),
            "removed_cves": sorted(set(ids) & removed),
            "status": status,
            "policy_sha256": c["policy_sha256"],
            "owner": c["owner"],
            "human_reassessment": "PENDING" if touched else "NOT_REQUESTED",
            "capsule_issuance": "NOT_PERFORMED",
            "execution_authority": False,
            "x402_delivery": "NOT_ATTEMPTED",
        })
    known = set(x for c in controls for x in c["source_cves"])
    unmatched = sorted(changed - known)
    out = {
        "schema": "csoai.source-control-impact/0.1",
        "source_measurement_sha256": measurement_envelope["measurement_sha256"],
        "mapping_sha256": source.digest(source.canonical(mapping)),
        "mapping_approval_evidence": "UNVERIFIED_DECLARATION_NOT_EXTERNAL_AUTHORITY",
        "mapped_control_n": len(controls),
        "review_required_n": sum(x["status"] == "REVIEW_REQUIRED" for x in results),
        "unapproved_map_n": sum(x["status"] == "HOLD_UNAPPROVED_MAPPING" for x in results),
        "unmapped_changed_cve_n": len(unmatched),
        "unmapped_changed_cves": unmatched,
        "controls": results,
        "claim": "SCOPE-LIMITED IMPACT PROPOSAL. NOT A COMPLIANCE GRADE.",
        "human_approval": "NOT_OBTAINED",
        "capsule_signature": "NOT_ISSUED",
        "recipient_acknowledgement": "NOT_OBSERVED",
    }
    return {"impact": out, "impact_sha256": source.digest(source.canonical(out))}


def verify(envelope):
    if not isinstance(envelope, dict) or set(envelope) != {"impact", "impact_sha256"}:
        raise ImpactError("invalid envelope")
    out = envelope["impact"]
    if not isinstance(out, dict) or out.get("schema") != "csoai.source-control-impact/0.1":
        raise ImpactError("invalid schema")
    if out.get("human_approval") != "NOT_OBTAINED" or out.get("capsule_signature") != "NOT_ISSUED":
        raise ImpactError("false human approval or signature claim")
    if out.get("recipient_acknowledgement") != "NOT_OBSERVED":
        raise ImpactError("false recipient acknowledgment")
    if any(x.get("execution_authority") is not False for x in out.get("controls", [])):
        raise ImpactError("false control authority claim")
    return source.digest(source.canonical(out)) == envelope["impact_sha256"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--measurement", type=Path)
    ap.add_argument("--mapping", type=Path)
    ap.add_argument("--output", type=Path)
    ap.add_argument("--verify", type=Path)
    args = ap.parse_args(argv)
    try:
        if args.verify:
            if not verify(json.loads(args.verify.read_text("utf-8"))):
                raise ImpactError("impact digest mismatch")
            print("INTEGRITY_OK_ONLY; HUMAN_AND_ISSUER_NOT_APPROVED")
            return 0
        if not args.measurement or not args.mapping:
            ap.error("both measurement and mapping are required")
        body = evaluate(json.loads(args.measurement.read_text("utf-8")),
                        json.loads(args.mapping.read_text("utf-8")))
        text = json.dumps(body, indent=2, ensure_ascii=False, sort_keys=True)
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(text + "\n", "utf-8")
        print("CONTROL_IMPACT", body["impact"]["mapped_control_n"],
              "REVIEW_REQUIRED", body["impact"]["review_required_n"],
              "UNMAPPED_CHANGED", body["impact"]["unmapped_changed_cve_n"])
    except (ImpactError, source.MeasureError, OSError, ValueError, KeyError, TypeError) as exc:
        print("HOLD: " + str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
