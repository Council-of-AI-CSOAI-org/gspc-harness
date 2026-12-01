"""Official Synthea CSV source replay + Croissant 1.1 metadata vs content integrity.

No patient records from real people, model training, human approval, signed root,
formal medical decision, remote tool action or x402 settlement.
"""
from __future__ import annotations
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path

import document_lineage_gate as lineage

SCHEMA = "csoai.synthea-croissant-source-drift/0.1"
KNOWN_SHA = "81afeb959d83666fab9509b3d14af7f11671c6929630d8e2d97d66e4d2c0517c"


class SyntheaError(ValueError):
    pass


def load(directory: Path):
    metadata = json.loads((directory / "source_acquisition.json").read_text("utf-8"))
    compressed = (directory / "conditions.csv.gz").read_bytes()
    if (metadata.get("schema") != "csoai.synthea-source-acquisition/0.1"
        or hashlib.sha256(compressed).hexdigest() != metadata.get("stored_member_gzip_sha256")):
        raise SyntheaError("compressed source digest/manifest mismatch")
    try:
        raw = gzip.decompress(compressed)
    except (ValueError, OSError) as exc:
        raise SyntheaError("Synthea CSV decompression failed") from exc
    if (len(raw) != 579074
        or metadata.get("selected_member_bytes") != len(raw)
        or hashlib.sha256(raw).hexdigest() != KNOWN_SHA
        or metadata.get("selected_member_sha256") != KNOWN_SHA):
        raise SyntheaError("original Synthea conditions.csv mismatch")
    descriptor = json.loads((directory / "synthea_croissant_11.json").read_text("utf-8"))
    if descriptor.get("dct:conformsTo") != "http://mlcommons.org/croissant/1.1":
        raise SyntheaError("Croissant version not pinned")
    return raw, descriptor, metadata


def csv_rows(raw: bytes):
    try:
        data = raw.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(data))
        wanted = ["START", "STOP", "PATIENT", "ENCOUNTER", "SYSTEM", "CODE", "DESCRIPTION"]
        if reader.fieldnames != wanted:
            raise SyntheaError("Synthea conditions columns changed")
        records = list(reader)
        if not records or any(None in r for r in records):
            raise SyntheaError("malformed Synthea CSV")
        return records
    except UnicodeDecodeError as exc:
        raise SyntheaError("invalid UTF-8") from exc


def one_code_change(raw: bytes) -> bytes:
    records = csv_rows(raw)
    if len(records) != 4017 or records[0]["CODE"] != "224295006":
        raise SyntheaError("pinned first condition record changed")
    old = b",224295006,"
    new = b",224295007,"
    lines = raw.splitlines(keepends=True)
    if lines[1].count(old) != 1:
        raise SyntheaError("first record code not found uniquely")
    lines[1] = lines[1].replace(old, new, 1)
    result = b"".join(lines)
    if (len(result) != len(raw)
        or sum(x != y for x, y in zip(result, raw)) != 1
        or len(csv_rows(result)) != 4017):
        raise SyntheaError("mutation changed more than one source byte/row")
    return result


def graph():
    return {
        "nodes": [
            {"id": "file:conditions.csv", "kind": "asset"},
            {"id": "dataset:synthea-conditions", "kind": "dataset"},
            {"id": "training:synthetic-feature", "kind": "training"},
            {"id": "gspc:source-provenance", "kind": "measurement"},
            {"id": "claim:synthea-source-clean", "kind": "claim"},
            {"id": "capsule:synthea", "kind": "capsule"},
            {"id": "x402:synthea-evidence", "kind": "delivery"},
        ],
        "edges": [
            ["file:conditions.csv", "dataset:synthea-conditions"],
            ["dataset:synthea-conditions", "training:synthetic-feature"],
            ["dataset:synthea-conditions", "gspc:source-provenance"],
            ["gspc:source-provenance", "claim:synthea-source-clean"],
            ["claim:synthea-source-clean", "capsule:synthea"],
            ["capsule:synthea", "x402:synthea-evidence"],
        ],
    }


def study(directory: Path):
    raw, croissant, acquisition = load(directory)
    baseline = lineage.baseline_manifest({"conditions.csv": raw}, edition="official-synthea-sample-snapshot-20261201")
    pinned = lineage.sha(lineage.canonical(baseline))
    descriptor = lineage.inspect_croissant_subset(croissant, baseline)
    mutated = one_code_change(raw)
    clean = lineage.impact(baseline, {"conditions.csv": raw}, graph(),
                           trusted_manifest_sha256=pinned, descriptor=croissant)
    changed = lineage.impact(baseline, {"conditions.csv": mutated}, graph(),
                             trusted_manifest_sha256=pinned, descriptor=croissant)
    if not lineage.verify(clean) or not lineage.verify(changed):
        raise SyntheaError("digest-integrity failure")
    before = clean["observation"]
    after = changed["observation"]
    if (before["changed_file_n"] != 0 or after["changed_file_n"] != 1
        or "capsule:synthea" not in after["held_downstream_nodes"]
        or "x402:synthea-evidence" not in after["held_downstream_nodes"]):
        raise SyntheaError("unexpected data-to-capsule propagation")
    return {
        "schema": SCHEMA,
        "date": "2026-12-01",
        "source_type": "REAL_PUBLIC_SYNTHEA_GENERATED_SYNTHETIC_CONDITIONS_CSV",
        "source_zip_sha256_recorded_not_embedded": acquisition["downloaded_zip_sha256"],
        "original_csv_sha256": KNOWN_SHA,
        "original_csv_bytes": len(raw),
        "source_csv_records": len(csv_rows(raw)),
        "croissant_descriptor_sha256": lineage.sha(lineage.canonical(croissant)),
        "croissant_source_parity": descriptor["status"],
        "official_mlcroissant_1_1_1_validation": "SEPARATE_CI_TEST",
        "change_type": "SINGLE_CELL_CODE_ONE_BYTE",
        "source_bytes_changed": sum(x != y for x, y in zip(raw, mutated)),
        "changed_csv_sha256": lineage.sha(mutated),
        "changed_csv_bytes": len(mutated),
        "changed_record_count": 1,
        "clean_source_changed_n": before["changed_file_n"],
        "mutated_source_changed_n": after["changed_file_n"],
        "mutated_dependency_nodes_held_n": len(after["held_downstream_nodes"]),
        "mutated_dependency_nodes": after["held_downstream_nodes"],
        "unmodified_monitor_status": before["decision"],
        "mutated_status": after["decision"],
        "root_ceremony": "NOT_RUN",
        "human_approval": "NOT_OBTAINED",
        "clinical_validity": "NOT_MEASURED",
        "full_croissant_record_loading": "NOT_TESTED",
        "real_model_retraining": "NOT_ATTEMPTED",
        "x402_paid_delivery": "NOT_ATTEMPTED",
        "outside_operator_acceptance": "NOT_OBSERVED",
        "limitations": [
            "Official pre-generated Synthea source is synthetic, not clinical ground truth",
            "Source ZIP origin is URL and locally recorded hash, not independently signed upstream attestation",
            "Croissant metadata validation and file hash integrity are distinct tests",
            "A one-record corruption is a controlled fixture, not observed data poisoning in production",
            "Hashing cannot detect false data that was already present in the pinned original source",
        ],
    }
