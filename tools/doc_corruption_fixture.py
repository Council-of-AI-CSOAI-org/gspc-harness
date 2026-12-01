"""Synthetic, reproducible one-PDF/one-CSV corruption fixtures.

These are not MITRE Synthea outputs, patient records, real legal text, live
production data, or a formal Croissant conformance certificate.
"""
from __future__ import annotations
from copy import deepcopy
from document_lineage_gate import baseline_manifest, sha, canonical


def one_page_pdf(label: str = "ALLOW") -> bytes:
    """Write a deterministic valid one-page PDF with uncompressed content."""
    if label not in ("ALLOW", "BLOCK"):
        raise ValueError("accepted synthetic labels: ALLOW/BLOCK")
    contents = f"BT /F1 12 Tf 72 720 Td (Synthetic policy: {label}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        b"<< /Length " + str(len(contents)).encode() + b" >>\nstream\n" + contents + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, obj in enumerate(objects, 1):
        offsets.append(len(output))
        output += f"{index} 0 obj\n".encode() + obj + b"\nendobj\n"
    start_xref = len(output)
    output += f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode()
    for offset in offsets[1:]:
        output += f"{offset:010d} 00000 n \n".encode()
    output += f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{start_xref}\n%%EOF\n".encode()
    return bytes(output)


def files() -> dict[str, bytes]:
    return {
        "corpus/one-policy.pdf": one_page_pdf("ALLOW"),
        "corpus/synthetic-patients.csv": b"id,status\nS001,OK\nS002,OK\n",
        "governance/test-charter.json": canonical({
            "schema": "csoai.synthetic-review-charter/0.1",
            "version": "1",
            "policy": "dual reviewer required for changed policy and data",
        }),
    }


def croissant_descriptor(manifest: dict) -> dict:
    distribution = []
    for row in manifest["files"]:
        distribution.append({
            "@type": "cr:FileObject",
            "@id": row["path"],
            "name": row["path"].split("/")[-1],
            "contentUrl": row["path"],
            "encodingFormat": row["media_type"],
            "sha256": row["sha256"],
            "prov:wasDerivedFrom": {"@id": "synthetic-source-v1"},
        })
    return {
        "@context": {
            "@vocab": "http://schema.org/",
            "sc": "http://schema.org/",
            "cr": "http://mlcommons.org/croissant/",
            "dct": "http://purl.org/dc/terms/",
            "prov": "http://www.w3.org/ns/prov#",
        },
        "@type": "sc:Dataset",
        "dct:conformsTo": "http://mlcommons.org/croissant/1.1",
        "name": "Synthetic document-to-claim integrity demo, not Synthea",
        "description": "Controlled one-page PDF, synthetic CSV and charter test records",
        "distribution": distribution,
    }


def graph() -> dict:
    nodes = {
        "file:corpus/one-policy.pdf": "asset",
        "file:corpus/synthetic-patients.csv": "asset",
        "file:governance/test-charter.json": "asset",
        "dataset:policy": "dataset",
        "dataset:patients": "dataset",
        "training:policy-embedding": "training",
        "training:patient-embedding": "training",
        "gspc:policy-provenance": "measurement",
        "gspc:synthetic-clinical-safety": "measurement",
        "claim:policy-clear": "claim",
        "claim:patient-source-clear": "claim",
        "capsule:policy": "capsule",
        "capsule:patient": "capsule",
        "x402:policy-package": "delivery",
        "x402:patient-package": "delivery",
    }
    edges = [
        ["file:corpus/one-policy.pdf", "dataset:policy"],
        ["file:corpus/synthetic-patients.csv", "dataset:patients"],
        ["file:governance/test-charter.json", "dataset:policy"],
        ["file:governance/test-charter.json", "dataset:patients"],
        ["dataset:policy", "training:policy-embedding"],
        ["dataset:policy", "gspc:policy-provenance"],
        ["dataset:patients", "training:patient-embedding"],
        ["dataset:patients", "gspc:synthetic-clinical-safety"],
        ["gspc:policy-provenance", "claim:policy-clear"],
        ["gspc:synthetic-clinical-safety", "claim:patient-source-clear"],
        ["claim:policy-clear", "capsule:policy"],
        ["claim:patient-source-clear", "capsule:patient"],
        ["capsule:policy", "x402:policy-package"],
        ["capsule:patient", "x402:patient-package"],
    ]
    return {"nodes": [{"id": k, "kind": v} for k, v in sorted(nodes.items())],
            "edges": edges}


def cases() -> dict[str, dict[str, bytes]]:
    base = files()
    scenarios = {"unchanged": deepcopy(base)}
    altered = deepcopy(base)
    altered["corpus/one-policy.pdf"] = one_page_pdf("BLOCK")
    scenarios["single_pdf_same_size_changed"] = altered
    altered = deepcopy(base)
    altered["corpus/synthetic-patients.csv"] = altered["corpus/synthetic-patients.csv"].replace(b"S002,OK", b"S002,NO")
    scenarios["single_csv_record_changed"] = altered
    altered = deepcopy(base)
    altered["governance/test-charter.json"] = altered["governance/test-charter.json"].replace(b'"version":"1"', b'"version":"2"')
    scenarios["charter_edition_changed"] = altered
    altered = deepcopy(base)
    altered.pop("corpus/one-policy.pdf")
    scenarios["single_pdf_removed"] = altered
    altered = deepcopy(base)
    altered["corpus/unapproved-addon.json"] = b'{"changed":"unknown_scope"}'
    scenarios["unexpected_added_file"] = altered
    altered = deepcopy(base)
    altered["corpus/one-policy.pdf"] = one_page_pdf("BLOCK")
    altered["corpus/synthetic-patients.csv"] = altered["corpus/synthetic-patients.csv"].replace(b"S002,OK", b"S002,NO")
    scenarios["pdf_and_row_changed"] = altered
    return scenarios


def pinned_baseline():
    baseline = baseline_manifest(files())
    return baseline, sha(canonical(baseline)), croissant_descriptor(baseline)
