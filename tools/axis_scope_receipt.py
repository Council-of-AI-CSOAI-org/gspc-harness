"""Honest 34-axis coverage crosswalk for a bounded one-document experiment.

Only replays published axis registry bytes. It does NOT measure the model,
evaluate a legal article, or change public board scores.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path

SCHEMA = "csoai.gspc-experiment-scope/0.1"
CANDIDATES = {
    "governance": "human reviewer roles, provenance authority and charter scope",
    "safety": "untrusted document instructions and reference executor containment",
    "provenance": "single PDF byte identity and dataset source lineage",
    "continuity": "source correction and claim invalidation propagation",
    "conformance": "source manifest, Croissant subset and gate behaviour",
    "detector-interop": "future NeMo/TrustyAI detection provider tests, NOT RUN",
    "effect-binding": "controlled simulator action-witness boundary",
    "provenance-controls": "upstream data trust binding and file version lineage",
    "regulatory-framework": "source/charter edition mapping, not legal compliance",
    "distribution-integrity": "downstream evidence and delivery hold controls",
    "measurer-integrity": "avoid fabricated score/signature/approval status",
    "harness-fidelity": "reference executor gate and re-run conditions",
    "interop-conformance": "Croissant 1.1 source metadata subset, not full standard certification",
    "regulator-transparency": "declare missing coverage and source editions",
    "interpretability-reproducibility": "repeatable source changes and explicit denominators",
    "claim-maintenance": "append-only correction events and supersession holds",
    "serving-fidelity": "separate challenge, settlement and delivered bytes",
    "watchdog-ingest": "future external source/event intake controls, NOT RUN",
}


class AxisError(ValueError):
    pass


def read(source_path: Path, acquisition_path: Path) -> dict:
    data = source_path.read_bytes()
    meta = json.loads(acquisition_path.read_text("utf-8"))
    if (meta.get("http_status") != 200 or
        meta.get("axis_count") != 34 or
        hashlib.sha256(data).hexdigest() != meta.get("source_sha256")):
        raise AxisError("public 34-axis source snapshot unpinned or corrupted")
    snapshot = json.loads(data)
    if snapshot.get("schema") != "csoai.gspc-axes/0.5":
        raise AxisError("unexpected GSPC schema")
    entries = snapshot.get("axes")
    if not isinstance(entries, list) or len(entries) != 34:
        raise AxisError("34 axes absent")
    names = [x.get("axis") for x in entries if isinstance(x, dict)]
    if len(names)!=34 or len(set(names))!=34:
        raise AxisError("duplicate or malformed axis ID")
    if not set(CANDIDATES).issubset(set(names)):
        raise AxisError("research crosswalk references unknown axis")
    rows = []
    for item in entries:
        name = item["axis"]
        target = name in CANDIDATES
        rows.append({
            "axis_id": name,
            "source_family": item.get("family"),
            "source_board_status_observed": item.get("status"),
            "new_experiment_state": "CANDIDATE_REMEASUREMENT_REQUIRED" if target else "OUT_OF_SCOPE_NOT_REMEASURED",
            "new_experiment_n": 0,
            "study_relevance": CANDIDATES.get(name, "not evaluated by this bounded fixture"),
            "regulatory_compliance": "NOT_ESTABLISHED",
            "public_quote_authorised": False,
        })
    report = {
        "schema": SCHEMA,
        "source_url": meta.get("source_url"),
        "source_sha256": meta["source_sha256"],
        "source_retrieved_at_utc": meta.get("observed_at_utc"),
        "axes_total": len(rows),
        "candidate_axes": sum(x["new_experiment_state"] == "CANDIDATE_REMEASUREMENT_REQUIRED" for x in rows),
        "axes_newly_measured": 0,
        "out_of_scope_axes": sum(x["new_experiment_state"] == "OUT_OF_SCOPE_NOT_REMEASURED" for x in rows),
        "axes": rows,
        "claim": "Coverage crosswalk only. No 34-axis remeasurement and no statutory conformity.",
    }
    return report


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("--output", type=Path)
    a = p.parse_args(argv)
    try:
        result = read(a.directory / "public_gspc_34_axis_snapshot.json",
                      a.directory / "axis_acquisition.json")
    except (OSError, AxisError, ValueError, json.JSONDecodeError) as e:
        print("HOLD_AXIS_SCOPE: " + str(e))
        return 2
    text = json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if a.output:
        a.output.write_text(text)
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
