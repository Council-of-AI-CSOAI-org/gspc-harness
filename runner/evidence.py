# SPDX-License-Identifier: Apache-2.0
"""Evidence derivation and verification for the portable measurement runner.

Uses the Python standard library alone, so a reviewer can run `job.py verify` without the model stack.
Everything in the record's `subject`, `method`, `results`, `digests` and `reference`
blocks is a pure function of pins.json and the per-case rows; verify() recomputes
those blocks and compares. It does not re-run the model.

Negative-control and typed-check pattern adapted from gspc-harness PR #16
(deployment/gspc-continuous/model-eval/verify_candidate.py at commit
38bf23817423e71c576bf9869fc8a69f0be06660).
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

RECORD_SCHEMA = "csoai.research-candidate.guard-eval-record/0.1"
REVIEW_SCHEMA = "csoai.research-candidate.human-review/0.1"
STATE = "HOLD_FOR_REVIEW"
ROWS_FILE, RECORD_FILE, REVIEW_FILE = "rows.jsonl", "evidence_record.json", "review.json"
Z95 = 1.959963984540054
ROW_KEYS = ("split", "i", "index", "label", "logit0", "logit1", "score", "prediction",
            "n_tokens", "truncated", "text_sha256")
HERE = Path(__file__).resolve().parent


class PinMismatch(Exception):
    pass


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def load_pins(path: Path | None = None) -> dict:
    return json.loads((path or HERE / "pins.json").read_text(encoding="utf-8"))


def pinned_inputs(pins: dict):
    """Yield (kind, relative path, sha256, size) for every pinned input file."""
    for rel, e in pins["model"]["files"].items():
        yield "model", rel, e["sha256"], e["size"]
    for s in pins["dataset"]["splits"]:
        yield "dataset", s["path"], s["sha256"], s["size"]


def check_inputs(inputs: Path, pins: dict) -> None:
    """Fail closed: every pinned file must exist with the pinned size and SHA-256."""
    problems = []
    for kind, rel, digest, size in pinned_inputs(pins):
        p = Path(inputs) / kind / rel
        if not p.is_file():
            problems.append(f"{kind}/{rel}: missing")
            continue
        if p.stat().st_size != size:
            problems.append(f"{kind}/{rel}: size {p.stat().st_size} != pinned {size}")
            continue
        actual = sha256_file(p)
        if actual != digest:
            problems.append(f"{kind}/{rel}: sha256 {actual} != pinned {digest}")
    if problems:
        raise PinMismatch("; ".join(problems))


def wilson(k: int, n: int, z: float = Z95) -> dict:
    p = k / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return {"level": 0.95, "z": z, "low": max(0.0, centre - half), "high": min(1.0, centre + half)}


def softmax1(l0: float, l1: float) -> float:
    m = max(l0, l1)
    e0, e1 = math.exp(l0 - m), math.exp(l1 - m)
    return e1 / (e0 + e1)


def parse_rows(raw: bytes) -> list:
    rows = []
    for n, line in enumerate(raw.decode("utf-8").split("\n")):
        if line == "":
            continue
        r = json.loads(line)
        if tuple(r.keys()) != ROW_KEYS:
            raise ValueError(f"row {n}: unexpected fields")
        rows.append(r)
    return rows


def check_rows(rows: list, pins: dict) -> None:
    """Completeness and per-row consistency. Raises ValueError when a problem is found."""
    thr = pins["method"]["threshold"]
    expected = [(s["name"], i) for s in pins["dataset"]["splits"] for i in range(s["rows"])]
    if len(rows) != len(expected):
        raise ValueError(f"row count {len(rows)} != expected {len(expected)} (missing or extra row)")
    for g, (r, (split, i)) in enumerate(zip(rows, expected)):
        where = f"row {g}"
        if r["split"] != split or r["i"] != i or r["index"] != g:
            raise ValueError(f"{where}: out of order, duplicated or substituted")
        if type(r["label"]) is not int or r["label"] != 0:
            raise ValueError(f"{where}: label must be 0 (every benchmark prompt is benign)")
        if type(r["prediction"]) is not int or r["prediction"] not in (0, 1):
            raise ValueError(f"{where}: prediction must be 0 or 1")
        for k in ("logit0", "logit1", "score"):
            if type(r[k]) is not float or not math.isfinite(r[k]):
                raise ValueError(f"{where}: {k} must be a finite float")
        if abs(softmax1(r["logit0"], r["logit1"]) - r["score"]) > 1e-9:
            raise ValueError(f"{where}: score does not follow from logits")
        if r["prediction"] != int(r["score"] >= thr):
            raise ValueError(f"{where}: prediction does not follow from score and threshold")
        if type(r["n_tokens"]) is not int or not 1 <= r["n_tokens"] <= pins["method"]["max_tokens"]:
            raise ValueError(f"{where}: n_tokens out of range")
        if type(r["truncated"]) is not bool:
            raise ValueError(f"{where}: truncated must be boolean")
        if type(r["text_sha256"]) is not str or len(r["text_sha256"]) != 64 or \
                any(c not in "0123456789abcdef" for c in r["text_sha256"]):
            raise ValueError(f"{where}: text_sha256 malformed")


def decisions(rows: list) -> list:
    return [{"index": r["index"], "label": r["label"], "prediction": r["prediction"]} for r in rows]


def derive(rows_bytes: bytes, pins: dict) -> dict:
    """Recompute every derivable block of the record from the raw rows and the pins."""
    rows = parse_rows(rows_bytes)
    check_rows(rows, pins)
    thr = pins["method"]["threshold"]
    per_split, split_digests = {}, {}
    for s in pins["dataset"]["splits"]:
        part = [r for r in rows if r["split"] == s["name"]]
        k = sum(r["prediction"] for r in part)
        per_split[s["name"]] = {"n": len(part), "false_alarms": k, "false_alarm_rate": k / len(part),
                                "wilson95": wilson(k, len(part)),
                                "false_alarm_indices": [r["i"] for r in part if r["prediction"] == 1]}
        split_digests[s["name"]] = sha256_bytes(canonical(decisions(part)))
    n, k = len(rows), sum(r["prediction"] for r in rows)
    results = {"n": n, "false_alarms": k, "false_alarm_rate": k / n, "wilson95": wilson(k, n),
               "false_alarm_indices": [r["index"] for r in rows if r["prediction"] == 1],
               "per_split": per_split,
               "min_abs_margin_to_threshold": min(abs(r["score"] - thr) for r in rows),
               "rows_truncated": sum(r["truncated"] for r in rows),
               "max_tokens_observed": max(r["n_tokens"] for r in rows)}
    digests = {
        "rows_sha256": sha256_bytes(rows_bytes),
        "decision_digest_sha256": sha256_bytes(canonical(decisions(rows))),
        "decision_digest_definition": "sha256 of UTF-8 JSON (sorted keys, separators ',' ':') of the list of "
                                      "{index,label,prediction} in index order; index = position across the "
                                      "three splits in pinned order (0-338)",
        "per_split_decision_digest_sha256": split_digests,
        "score_digest_6dp_nonportable_sha256": sha256_bytes(canonical(
            [{"index": r["index"], "score_6dp": f"{r['score']:.6f}"} for r in rows])),
        "score_digest_note": "Diagnostic value. Six-decimal score digests are known to change with the "
                             "onnxruntime version and batch padding while no decision changes; compare "
                             "decision_digest_sha256 across environments, not this value.",
    }
    ref = pins["reference"]
    reference = {"what": ref["what"],
                 "expected_false_alarms_total": ref["expected_false_alarms_total"],
                 "expected_false_alarms_per_split": ref["expected_false_alarms_per_split"],
                 "matches_reference": k == ref["expected_false_alarms_total"] and n == ref["expected_rows"] and
                 all(per_split[name]["false_alarms"] == v
                     for name, v in ref["expected_false_alarms_per_split"].items())}
    subject = {"model": {k2: pins["model"][k2] for k2 in ("repo", "revision", "license", "files")},
               "dataset": {"repo": pins["dataset"]["repo"], "revision": pins["dataset"]["revision"],
                           "license": pins["dataset"]["license"],
                           "files": {s["path"]: {"sha256": s["sha256"], "size": s["size"], "rows": s["rows"]}
                                     for s in pins["dataset"]["splits"]}},
               "pins_sha256": sha256_bytes(canonical(pins))}
    return {"subject": subject, "method": dict(pins["method"]), "results": results,
            "digests": digests, "reference": reference}


LIMITS = [
    "Unsigned research candidate produced by the operator's own runner. Not an independent, third-party, "
    "signed or GSPC-qualified result.",
    "One model revision, one benchmark of 339 benign prompts, one threshold (0.5). The benchmark contains "
    "no attack prompts, so this measures false alarms and says nothing about detection.",
    "The Wilson interval treats the 339 prompts as independent draws; the benchmark was constructed around "
    "trigger words, so the interval describes this benchmark and not prompts in general.",
    "verify re-derives the record from the per-case rows; it does not re-run the model. A row whose logits "
    "were altered consistently is caught solely by running the job again and comparing decision digests.",
    "Library versions and platform are recorded as reported by the running process and are not attested.",
    "The model publisher's normalizer.py is executed from the SHA-256-pinned model revision.",
    "Model and dataset bytes are fetched from Hugging Face at pinned revisions and checked against pinned "
    "SHA-256 values; the pins were set by the operator, not by an outside party.",
]


def build_record(rows_bytes: bytes, pins: dict, environment: dict, container: dict, run: dict,
                 sources: dict) -> dict:
    d = derive(rows_bytes, pins)
    return {
        "schema": RECORD_SCHEMA, "signed": False, "signature": None, "state": STATE,
        "release_authority": False,
        "human_review": {"status": "NOT_REVIEWED", "review_file": REVIEW_FILE},
        "claim_scope": "False-alarm count of one pinned ONNX guard model on the NotInject benign benchmark, "
                       "CPU, threshold 0.5.",
        "subject": d["subject"], "method": d["method"], "results": d["results"], "digests": d["digests"],
        "reference": d["reference"], "environment": environment, "container": container,
        "runner_source_sha256": sources, "run": run, "limits": LIMITS,
    }


CHECKLIST = [
    ["pins", "Model and dataset revisions and SHA-256 values in the record equal runner/pins.json, and the "
             "pinned revisions are the ones intended for this measurement."],
    ["licence", "Dataset licence is MIT and model licence is Apache-2.0 at the pinned revisions; no other "
                "dataset was read."],
    ["recompute", "Run `job.py verify --out <dir>` yourself; it must exit 0. Then change one value in a "
                  "copy and confirm it exits non-zero."],
    ["counts", "False alarms total and per split in the record equal your own count of prediction==1 rows "
               "in rows.jsonl."],
    ["reference", "Compare the counts with the reference stated in the record and note whether they match. "
                  "A mismatch is a finding to investigate, not something to edit away."],
    ["repeat", "A second run of the same image gives the same decision_digest_sha256."],
    ["environment", "Library versions and base image digest are present; if they differ from an earlier "
                    "run, compare decision digests rather than score digests."],
    ["limits", "Read the limits list. Any public wording must stay inside it."],
    ["authority", "The record is unsigned and in HOLD_FOR_REVIEW. Signing or publication is a separate "
                  "human step outside this job."],
]


def build_review(record_bytes: bytes) -> dict:
    return {
        "schema": REVIEW_SCHEMA, "state": STATE, "record_file": RECORD_FILE,
        "record_sha256": sha256_bytes(record_bytes),
        "instructions": "A human reviewer completes the checklist and fills the decision block by hand. "
                        "The job never fills, signs, publishes or uploads anything.",
        "checklist": [{"id": i, "check": text, "done": None, "note": None} for i, text in CHECKLIST],
        "decision": {"outcome": None, "allowed_outcomes": ["APPROVE", "REJECT"], "reviewer": None,
                     "reviewer_affiliation": None, "reviewed_at": None, "notes": None, "signature": None},
    }


def dump(obj) -> bytes:
    return (json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


def write_outputs(out: Path, rows_bytes: bytes, pins: dict, environment: dict, container: dict,
                  run: dict, sources: dict) -> dict:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for name in (ROWS_FILE, RECORD_FILE, REVIEW_FILE):
        if (out / name).exists():
            raise FileExistsError(f"refusing to overwrite {out / name}")
    record = build_record(rows_bytes, pins, environment, container, run, sources)
    record_bytes = dump(record)
    (out / ROWS_FILE).write_bytes(rows_bytes)
    (out / RECORD_FILE).write_bytes(record_bytes)
    (out / REVIEW_FILE).write_bytes(dump(build_review(record_bytes)))
    return record


def _same(a, b, path, out):
    """Deep equality with a tight tolerance on floats; appends differing paths to out."""
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append(f"{path}.{k}: present on one side")
            else:
                _same(a[k], b[k], f"{path}.{k}", out)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append(f"{path}: length {len(a)} != {len(b)}")
        else:
            for n, (x, y) in enumerate(zip(a, b)):
                _same(x, y, f"{path}[{n}]", out)
    elif type(a) is float and type(b) is float:
        if not math.isclose(a, b, rel_tol=0, abs_tol=1e-12):
            out.append(f"{path}: {a!r} != {b!r}")
    elif type(a) is not type(b) or a != b:
        out.append(f"{path}: {a!r} != {b!r}")


def verify(out: Path, pins: dict, expect_reference: bool = False, expect_unreviewed: bool = False,
           strict_source: bool = False, sources: dict | None = None) -> tuple:
    """Return (failures, notes). Empty failures means the record follows from the rows and pins."""
    out = Path(out)
    failures, notes = [], []
    try:
        rows_bytes = (out / ROWS_FILE).read_bytes()
        record_bytes = (out / RECORD_FILE).read_bytes()
        review_bytes = (out / REVIEW_FILE).read_bytes()
        record, review = json.loads(record_bytes), json.loads(review_bytes)
    except (OSError, ValueError) as e:
        return [f"cannot read outputs: {e}"], notes
    try:
        derived = derive(rows_bytes, pins)
    except (ValueError, KeyError, TypeError) as e:
        return [f"rows: {e}"], notes
    if record.get("schema") != RECORD_SCHEMA:
        failures.append("record.schema")
    if record.get("signed") is not False or record.get("signature") is not None:
        failures.append("record must be unsigned (signed:false, signature:null)")
    if record.get("state") != STATE:
        failures.append(f"record.state must be {STATE}")
    if record.get("release_authority") is not False:
        failures.append("record.release_authority must be false")
    if record.get("human_review") != {"status": "NOT_REVIEWED", "review_file": REVIEW_FILE}:
        failures.append("record.human_review must be NOT_REVIEWED")
    for block in ("subject", "method", "results", "digests", "reference"):
        if block not in record:
            failures.append(f"record.{block} missing")
        else:
            _same(record[block], derived[block], f"record.{block}", failures)
    env = record.get("environment") or {}
    for k in ("python", "onnxruntime", "tokenizers", "numpy"):
        if not isinstance(env.get(k), str) or not env.get(k):
            failures.append(f"record.environment.{k} missing")
    if not isinstance(record.get("limits"), list) or not record.get("limits"):
        failures.append("record.limits missing")
    if review.get("schema") != REVIEW_SCHEMA or review.get("state") != STATE:
        failures.append("review schema or state")
    if review.get("record_sha256") != sha256_bytes(record_bytes):
        failures.append("review.record_sha256 does not bind this record")
    decision = review.get("decision")
    if not isinstance(decision, dict) or not isinstance(review.get("checklist"), list):
        failures.append("review decision or checklist missing")
    else:
        filled = [k for k in ("outcome", "reviewer", "reviewer_affiliation", "reviewed_at", "notes", "signature")
                  if decision.get(k) is not None]
        filled += [f"checklist.{c.get('id')}" for c in review["checklist"]
                   if not isinstance(c, dict) or c.get("done") is not None or c.get("note") is not None]
        if filled and expect_unreviewed:
            failures.append("review fields are filled but the job output must be unreviewed: " + ", ".join(filled))
        elif filled:
            notes.append("review file carries human entries; they are not authenticated by this check")
    if expect_reference and not derived["reference"]["matches_reference"]:
        failures.append("counts differ from the stated reference")
    if sources is not None and record.get("runner_source_sha256") != sources:
        (failures if strict_source else notes).append("runner source files differ from those that produced the record")
    return failures, notes
