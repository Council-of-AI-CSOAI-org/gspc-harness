"""Observed-source provenance / freshness measurement.

Reads pinned public CISA KEV snapshots plus Council public capsule, x402 and
external-use indexes. It does NOT sign, authorise, certify, execute cloud
operations, or complete payments. No credentials, exploits or active scans.
"""
from __future__ import annotations

import argparse
import collections
import copy
import datetime
import hashlib
import json
import re
import sys
import urllib.request
from pathlib import Path

BEFORE_SHA = "7ccba8e1223ccec82d12c7736bf3fae11e5bee86"
AFTER_SHA = "2e72167134c741e68926dacbbb632ab543b28f13"
ROOT = "https://raw.githubusercontent.com/cisagov/kev-data/"
SOURCES = {
    "cisa_before": ROOT + BEFORE_SHA + "/known_exploited_vulnerabilities.json",
    "cisa_after": ROOT + AFTER_SHA + "/known_exploited_vulnerabilities.json",
    "capsule_index": "https://councilof.ai/measurement-capsules/v0.2/index.json",
    "x402_catalogue": "https://councilof.ai/x402/index.json",
    "external_use": "https://councilof.ai/interop/external-use.json",
}
CVE = re.compile(r"^CVE-[0-9]{4}-[0-9]{4,19}$")


class MeasureError(ValueError):
    pass


def canonical(x):
    return json.dumps(x, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest(x):
    return hashlib.sha256(x).hexdigest()


def obtain_live():
    out = {}
    for key, url in SOURCES.items():
        req = urllib.request.Request(url, headers={"Accept": "application/json",
              "User-Agent": "Council-research-source-observer/0.1"})
        with urllib.request.urlopen(req, timeout=15) as r:
            if r.status != 200 or r.url != url:
                raise MeasureError("source status or redirect mismatch: " + key)
            body = r.read(5_000_001)
            if len(body) > 5_000_000:
                raise MeasureError("source exceeds size limit: " + key)
            out[key] = body
    return out


def load_cached(directory: Path):
    return {key: (directory / (key + ".json")).read_bytes() for key in SOURCES}


def parse_all(data):
    parsed = {}
    for key, body in data.items():
        try:
            val = json.loads(body)
        except (ValueError, UnicodeDecodeError) as exc:
            raise MeasureError("invalid JSON: " + key) from exc
        if not isinstance(val, dict):
            raise MeasureError("source must be JSON object: " + key)
        parsed[key] = val
    if set(parsed) != set(SOURCES):
        raise MeasureError("missing source")
    return parsed


def cisa_map(data):
    if (not isinstance(data.get("vulnerabilities"), list)
            or type(data.get("count")) is not int
            or data["count"] != len(data["vulnerabilities"])):
        raise MeasureError("CISA count mismatch")
    result = {}
    for item in data["vulnerabilities"]:
        if not isinstance(item, dict) or not isinstance(item.get("cveID"), str):
            raise MeasureError("invalid KEV item")
        key = item["cveID"]
        if not CVE.fullmatch(key) or key in result:
            raise MeasureError("invalid/duplicate CVE")
        result[key] = item
    for key in ("catalogVersion", "dateReleased"):
        if not isinstance(data.get(key), str) or not data[key]:
            raise MeasureError("CISA missing provenance " + key)
    return result


def cisa_diff(older, newer):
    old = cisa_map(older)
    new = cisa_map(newer)
    if older["dateReleased"] >= newer["dateReleased"]:
        raise MeasureError("source versions out of chronological order")
    added = sorted(set(new) - set(old))
    removed = sorted(set(old) - set(new))
    modified = sorted(k for k in set(old) & set(new) if old[k] != new[k])
    fields = collections.Counter()
    for k in modified:
        for field in set(old[k]) | set(new[k]):
            if old[k].get(field) != new[k].get(field):
                fields[field] += 1
    return {
        "older_version": older["catalogVersion"],
        "newer_version": newer["catalogVersion"],
        "older_released": older["dateReleased"],
        "newer_released": newer["dateReleased"],
        "older_entries": len(old), "newer_entries": len(new),
        "added_n": len(added), "removed_n": len(removed),
        "modified_existing_n": len(modified),
        "unchanged_existing_n": len(old) - len(removed) - len(modified),
        "modified_field_counts": dict(sorted(fields.items())),
        "added_cves": added, "removed_cves": removed,
        "modified_cves": modified,
        "before_cves": sorted(old), "after_cves": sorted(new),
        "provenance": {"older_commit": BEFORE_SHA, "newer_commit": AFTER_SHA},
    }


def capsule_measure(data):
    batches = data.get("batches")
    count = data.get("n_capsules_total")
    if data.get("schema") != "csoai.measurement-capsule-index/0.3":
        raise MeasureError("unsupported capsule index schema")
    if not isinstance(batches, list) or type(count) is not int:
        raise MeasureError("invalid capsule batch metadata")
    totals = [b.get("n_capsules") for b in batches]
    if any(type(n) is not int or n < 0 for n in totals) or sum(totals) != count:
        raise MeasureError("capsule batch count does not reconcile")
    if data.get("authority_state") != (
        "NONE: measurement only; this capsule grants and records no execution authority"
    ):
        raise MeasureError("capsule authority unexpectedly changed; hold")
    fresh = data.get("freshness")
    if not isinstance(fresh, dict) or not isinstance(fresh.get("adapters"), dict):
        raise MeasureError("capsule freshness not declared")
    by_state = collections.Counter(v.get("state", "INVALID")
        for v in fresh["adapters"].values() if isinstance(v, dict))
    pending = data.get("pending_source")
    if not isinstance(pending, list):
        raise MeasureError("pending sources absent")
    return {
        "schema": data["schema"], "as_of": data.get("as_of"),
        "date": data.get("date"), "batch_n": len(batches),
        "capsule_n": count, "declared_batch_signatures": dict(collections.Counter(
            str(b.get("signature_state")) for b in batches)),
        "index_root_declared": data.get("index_root"),
        "authority_state": "NONE",
        "adapter_states": dict(sorted(by_state.items())),
        "not_updated_adapters": fresh.get("not_updated", []),
        "pending_source_n": len(pending),
        "chain_prev_date": data.get("prev_date"),
        "chain_gap_days_declared": data.get("gap_days"),
        "scope": "PUBLIC_INDEX_METADATA_ONLY; NOT_SIGNED_BYTES_REPLAY",
    }


def x402_measure(data):
    if data.get("schema") != "csoai.reach-list/0.1":
        raise MeasureError("x402 catalogue schema mismatch")
    cols, rows, count = data.get("columns"), data.get("rows"), data.get("n")
    if not isinstance(cols, list) or not isinstance(rows, list):
        raise MeasureError("missing x402 listing")
    if type(count) is not int or len(rows) != count:
        raise MeasureError("x402 count mismatch")
    for f in ("key", "observed", "paid_observations"):
        if f not in cols:
            raise MeasureError("x402 missing column " + f)
    if any(not isinstance(row, list) or len(row) != len(cols) for row in rows):
        raise MeasureError("malformed x402 rows")
    obs = collections.Counter(str(row[cols.index("observed")]) for row in rows)
    paid = collections.Counter(str(row[cols.index("paid_observations")]) for row in rows)
    keys = [row[cols.index("key")] for row in rows]
    if len(set(keys)) != len(keys):
        raise MeasureError("duplicate x402 key")
    return {
        "schema": data["schema"], "listing_n": count,
        "newest_observation_declared": data.get("newest_observation"),
        "observed_statuses": dict(sorted(obs.items())),
        "paid_observations_field": dict(sorted(paid.items())),
        "payment_status": "NO_PAYMENT_OR_DELIVERY_RECEIPT_VERIFIED",
        "scope": "PUBLIC_CATALOGUE_METADATA_ONLY; NO_X402_PAYMENT_FLOW",
    }


def external_use_measure(data):
    if data.get("kind") != "csoai.public-external-evidence/0.1":
        raise MeasureError("external-use schema mismatch")
    if data.get("qualification") != "OWNER_REVIEWED_SOURCE_ONLY":
        raise MeasureError("external-use qualification changed")
    if data.get("not_regulatory_endorsement") is not True:
        raise MeasureError("missing external endorsement limitation")
    if data.get("unknown_is_not_zero") is not True:
        raise MeasureError("missing unknown-is-not-zero limitation")
    recs = data.get("records")
    if not isinstance(recs, list):
        raise MeasureError("external-use records unavailable")
    return {
        "records_n": len(recs), "reviewed_at": data.get("reviewed_at"),
        "qualification": data["qualification"],
        "scope": "CURATED_SOURCE_EVENTS_NOT_CUSTOMERS_OR_ADOPTION",
    }


def measure(raw, observed_at):
    if set(raw) != set(SOURCES) or not isinstance(observed_at, str) or not observed_at.endswith("Z"):
        raise MeasureError("missing source or timestamp")
    js = parse_all(raw)
    comparison = cisa_diff(js["cisa_before"], js["cisa_after"])
    capsules = capsule_measure(js["capsule_index"])
    x402 = x402_measure(js["x402_catalogue"])
    external = external_use_measure(js["external_use"])
    record = {
        "schema": "csoai.threat-source-measurement/0.1",
        "observed_at": observed_at,
        "study_type": "EXPLORATORY_LIVE_PUBLIC_SOURCE_REPLAY",
        "inputs": {k: {"url": SOURCES[k], "bytes": len(raw[k]),
                       "sha256": digest(raw[k])} for k in sorted(raw)},
        "cisa_source_drift": comparison,
        "council_capsule_index": capsules,
        "council_x402": x402,
        "council_external_use": external,
        "candidate_gspc_measure": {
            "domain": "provenance_and_freshness",
            "method": "PUBLIC_SOURCE_SNAPSHOT_RECONCILIATION",
            "admission": "SCOPED_SOURCE_MEASUREMENT; NOT_AN_AXIS_CERTIFICATION",
            "source_changed": comparison["added_n"] + comparison["modified_existing_n"]
                               + comparison["removed_n"] > 0,
            "exact_source_count_reconciled": True,
            "capsule_batch_counts_reconciled": True,
            "fresh_capsule_source_unknown": len(capsules["not_updated_adapters"]) > 0,
            "paid_service_acceptance": "UNMEASURED",
            "cryptographic_signature_verification": "NOT_RUN",
            "third_party_receipt": "NOT_OBSERVED",
        },
        "authority": "NONE",
        "capsule_signature": "NOT_ISSUED",
        "x402_payment": "NOT_ATTEMPTED",
        "recipient_acknowledgement": "NOT_OBSERVED",
        "interpretation": (
            "Measured data-source changes and catalogue/index metadata only. "
            "No vulnerability was exploited; no production guardrail, AI model, "
            "signed measurement capsule, independent recipient or payment was tested."
        ),
    }
    return {"measurement": record, "measurement_sha256": digest(canonical(record))}


def verify(envelope):
    if not isinstance(envelope, dict) or set(envelope) != {"measurement", "measurement_sha256"}:
        raise MeasureError("invalid envelope")
    item = envelope["measurement"]
    if not isinstance(item, dict) or item.get("schema") != "csoai.threat-source-measurement/0.1":
        raise MeasureError("unexpected source measurement schema")
    if item.get("authority") != "NONE" or item.get("capsule_signature") != "NOT_ISSUED":
        raise MeasureError("false authority or signature claim")
    if item.get("x402_payment") != "NOT_ATTEMPTED" or item.get("recipient_acknowledgement") != "NOT_OBSERVED":
        raise MeasureError("false payment or acceptance claim")
    candidate = item.get("candidate_gspc_measure")
    x402 = item.get("council_x402")
    if (not isinstance(candidate, dict) or
            candidate.get("paid_service_acceptance") != "UNMEASURED" or
            candidate.get("cryptographic_signature_verification") != "NOT_RUN"):
        raise MeasureError("unsupported GSPC or signature promotion")
    if not isinstance(x402, dict) or x402.get("payment_status") != (
            "NO_PAYMENT_OR_DELIVERY_RECEIPT_VERIFIED"):
        raise MeasureError("unsupported x402 payment claim")
    return digest(canonical(item)) == envelope["measurement_sha256"]


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--snapshot-dir", type=Path, help="Read pinned downloaded input JSON")
    p.add_argument("--save-snapshots", type=Path, help="Save raw public JSON for replay")
    p.add_argument("--output", type=Path, help="Write result JSON")
    p.add_argument("--verify", type=Path, help="Integrity-only verify an existing result")
    a = p.parse_args(argv)
    try:
        if a.verify:
            obj = json.loads(a.verify.read_text("utf-8"))
            if not verify(obj):
                raise MeasureError("record digest mismatch")
            print("SCOPED_INTEGRITY_OK; NO_AUTHORITY_OR_SIGNATURE")
            return 0
        raw = load_cached(a.snapshot_dir) if a.snapshot_dir else obtain_live()
        if a.save_snapshots:
            a.save_snapshots.mkdir(parents=True, exist_ok=True)
            for k, val in raw.items():
                (a.save_snapshots / (k + ".json")).write_bytes(val)
        stamp = datetime.datetime.now(datetime.timezone.utc).isoformat(
            timespec="microseconds").replace("+00:00", "Z")
        obj = measure(raw, stamp)
        text = json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=True)
        if a.output:
            a.output.parent.mkdir(parents=True, exist_ok=True)
            a.output.write_text(text + "\n", encoding="utf-8")
        print("PASS source counts, public index, x402 metadata; NOT signed/payments")
        d = obj["measurement"]
        print("CISA_DIFF", {k: d["cisa_source_drift"][k] for k in (
            "older_entries", "newer_entries", "added_n", "removed_n", "modified_existing_n")})
        print("CAPSULES", d["council_capsule_index"]["capsule_n"],
              "PENDING", d["council_capsule_index"]["pending_source_n"],
              "NOT_UPDATED", len(d["council_capsule_index"]["not_updated_adapters"]))
        print("X402", d["council_x402"]["listing_n"], d["council_x402"]["observed_statuses"])
        print("DIGEST", obj["measurement_sha256"])
    except (MeasureError, OSError, ValueError, TypeError, KeyError) as exc:
        print("HOLD: " + str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
