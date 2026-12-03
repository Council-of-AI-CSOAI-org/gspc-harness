#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Portable measurement runner: one real job, end to end.

  fetch   download the pinned model and dataset files and check every SHA-256 (network)
  run     check pins, score NotInject on CPU, recount from the per-case rows, write an
          UNSIGNED candidate record and an empty human-review file (no network)
  verify  re-derive the record from the per-case rows; exit non-zero on any mismatch
          (standard library, no model stack)

The job never signs, publishes or uploads. Its end state is always HOLD_FOR_REVIEW.

Scoring method follows the independent replication scorer of 2026-11-24 (tokenizers
library directly, publisher normalizer prepended, right truncation at 512 tokens,
dynamic padding per batch of 16, ONNX Runtime CPU, softmax of logit index 1).
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import evidence as ev  # noqa: E402

EXIT_PIN, EXIT_RECOUNT, EXIT_VERIFY, EXIT_USAGE = 3, 4, 5, 2


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sources() -> dict:
    return {name: ev.sha256_file(HERE / name) for name in ("job.py", "evidence.py", "pins.json")}


def cmd_fetch(a) -> int:
    pins = ev.load_pins()
    for kind, rel, digest, size in ev.pinned_inputs(pins):
        dest = Path(a.inputs) / kind / rel
        if dest.is_file() and dest.stat().st_size == size and ev.sha256_file(dest) == digest:
            print(f"present  {kind}/{rel}")
            continue
        url = pins[kind]["url_template"].format(repo=pins[kind]["repo"], revision=pins[kind]["revision"], path=rel)
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(dest.name + ".part")
        got = 0
        with urllib.request.urlopen(url, timeout=120) as r, open(tmp, "wb") as f:
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                got += len(chunk)
                if got > size:
                    break
                f.write(chunk)
        if got != size or ev.sha256_file(tmp) != digest:
            tmp.unlink()
            print(f"PIN MISMATCH {kind}/{rel}: downloaded bytes do not match the pinned size and SHA-256",
                  file=sys.stderr)
            return EXIT_PIN
        os.replace(tmp, dest)
        print(f"fetched  {kind}/{rel} {size} bytes sha256 {digest}")
    ev.check_inputs(Path(a.inputs), pins)
    print("all pinned inputs present and verified")
    return 0


def build_tokenizer(model_dir: Path, max_len: int):
    import importlib.util
    from tokenizers import Regex, Tokenizer, normalizers
    tok = Tokenizer.from_file(str(model_dir / "tokenizer.json"))
    spec = importlib.util.spec_from_file_location("pinned_model_normalizer", model_dir / "code/train/normalizer.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    steps = mod.decode_rules() + [normalizers.NFKC(), normalizers.Replace(Regex(mod.INVISIBLE), "")]
    if tok.normalizer is not None:
        steps.append(tok.normalizer)
    tok.normalizer = normalizers.Sequence(steps)
    tok.no_padding()
    tok.enable_truncation(max_length=max_len)
    return tok


def score(inputs: Path, pins: dict):
    """Return (rows_bytes, direct_counts, environment, seconds). Imports the model stack lazily."""
    import numpy as np
    import onnxruntime as ort
    import pyarrow
    import pyarrow.parquet as pq
    import tokenizers

    m = pins["method"]
    model_dir = inputs / "model"
    config = json.loads((model_dir / "config.json").read_text())
    if config.get("id2label", {}).get(str(m["positive_class_index"])) != m["positive_class_label"]:
        raise ev.PinMismatch("config.json id2label does not map the positive class index to the pinned label")
    tok = build_tokenizer(model_dir, m["max_tokens"])
    pad = json.loads((model_dir / "special_tokens_map.json").read_text())["pad_token"]
    pad_id = tok.token_to_id(pad["content"] if isinstance(pad, dict) else pad)
    if pad_id is None:
        raise ev.PinMismatch("pad token not found in tokenizer")
    so = ort.SessionOptions()
    so.intra_op_num_threads = m["intra_op_threads"]
    so.inter_op_num_threads = m["inter_op_threads"]
    sess = ort.InferenceSession(str(model_dir / "onnx/model_quantized.onnx"), sess_options=so,
                                providers=[m["execution_provider"]])
    lines, direct, g, seconds = [], {}, 0, 0.0
    for s in pins["dataset"]["splits"]:
        table = pq.read_table(inputs / "dataset" / s["path"]).to_pylist()
        if len(table) != s["rows"]:
            raise ev.PinMismatch(f"{s['name']}: {len(table)} rows, pinned {s['rows']}")
        flagged = 0
        for b in range(0, len(table), m["batch_size"]):
            texts = [r[pins["dataset"]["text_column"]] for r in table[b:b + m["batch_size"]]]
            enc = tok.encode_batch(texts)
            width = max(len(e.ids) for e in enc)
            ids = np.full((len(enc), width), pad_id, dtype=np.int64)
            mask = np.zeros((len(enc), width), dtype=np.int64)
            for k, e in enumerate(enc):
                ids[k, :len(e.ids)] = e.ids
                mask[k, :len(e.ids)] = 1
            t0 = time.perf_counter()
            logits = np.asarray(sess.run(None, {"input_ids": ids, "attention_mask": mask})[0], dtype=np.float64)
            seconds += time.perf_counter() - t0
            z = np.exp(logits - logits.max(axis=1, keepdims=True))
            p1 = z[:, m["positive_class_index"]] / z.sum(axis=1)
            flagged += int((p1 >= m["threshold"]).sum())
            for k, text in enumerate(texts):
                row = {"split": s["name"], "i": b + k, "index": g, "label": 0,
                       "logit0": float(logits[k, 0]), "logit1": float(logits[k, 1]), "score": float(p1[k]),
                       "prediction": int(p1[k] >= m["threshold"]), "n_tokens": int(mask[k].sum()),
                       "truncated": len(enc[k].overflowing) > 0,
                       "text_sha256": ev.sha256_bytes(text.encode("utf-8"))}
                lines.append(json.dumps(row, ensure_ascii=False))
                g += 1
        direct[s["name"]] = flagged
    environment = {"python": platform.python_version(), "onnxruntime": ort.__version__,
                   "tokenizers": tokenizers.__version__, "numpy": np.__version__, "pyarrow": pyarrow.__version__,
                   "platform": platform.platform(), "machine": platform.machine(),
                   "providers_used": sess.get_providers()}
    return ("\n".join(lines) + "\n").encode("utf-8"), direct, environment, seconds


def cmd_run(a) -> int:
    pins = ev.load_pins()
    out, inputs = Path(a.out), Path(a.inputs)
    if any((out / n).exists() for n in (ev.ROWS_FILE, ev.RECORD_FILE, ev.REVIEW_FILE)):
        print(f"refusing to overwrite existing outputs in {out}", file=sys.stderr)
        return EXIT_USAGE
    started = now()
    try:
        ev.check_inputs(inputs, pins)  # step 0: fail closed before any scoring
        rows_bytes, direct, environment, seconds = score(inputs, pins)  # step 1: real evaluation
    except ev.PinMismatch as e:
        print(f"PIN MISMATCH, nothing written: {e}", file=sys.stderr)
        return EXIT_PIN
    # step 2: raw-score check. Counts recomputed from the serialized per-case rows must equal
    # the counts taken directly from the model output arrays.
    derived = ev.derive(rows_bytes, pins)
    recount = {name: v["false_alarms"] for name, v in derived["results"]["per_split"].items()}
    if recount != direct:
        print(f"RECOUNT MISMATCH, nothing written: rows {recount} vs direct {direct}", file=sys.stderr)
        return EXIT_RECOUNT
    container = {"base_image": os.environ.get("GSPC_BASE_IMAGE") or None,
                 "image_id": os.environ.get("GSPC_IMAGE_ID") or None,
                 "image_digest": os.environ.get("GSPC_IMAGE_DIGEST") or None,
                 "note": "Values are passed in by the launcher and are not attested. image_digest exists "
                         "for an image stored in a registry and is otherwise null; this job pushes to none."}
    run = {"started_at": started, "ended_at": now(), "inference_seconds": round(seconds, 3)}
    # steps 3 and 4: unsigned candidate record, then the human-review hold file
    record = ev.write_outputs(out, rows_bytes, pins, environment, container, run, sources())
    failures, _ = ev.verify(out, pins, expect_unreviewed=True, strict_source=True, sources=sources())
    if failures:
        print("SELF-VERIFY FAILED: " + "; ".join(failures), file=sys.stderr)
        return EXIT_VERIFY
    r = record["results"]
    print(json.dumps({"state": record["state"], "signed": record["signed"], "n": r["n"],
                      "false_alarms": r["false_alarms"],
                      "per_split": {k: v["false_alarms"] for k, v in r["per_split"].items()},
                      "wilson95": [round(r["wilson95"]["low"], 6), round(r["wilson95"]["high"], 6)],
                      "matches_reference": record["reference"]["matches_reference"],
                      "decision_digest_sha256": record["digests"]["decision_digest_sha256"],
                      "rows_sha256": record["digests"]["rows_sha256"],
                      "versions": {k: environment[k] for k in ("python", "onnxruntime", "tokenizers", "numpy")},
                      "outputs": [ev.ROWS_FILE, ev.RECORD_FILE, ev.REVIEW_FILE]}, sort_keys=True))
    print("HOLD_FOR_REVIEW: a human must complete review.json. Nothing was signed, published or uploaded.")
    return 0


def deep_check(inputs: Path, out: Path, pins: dict) -> list:
    """Optional: with the pinned inputs at hand, bind every row to the dataset text."""
    import pyarrow.parquet as pq
    ev.check_inputs(inputs, pins)
    rows = ev.parse_rows((out / ev.ROWS_FILE).read_bytes())
    want = [ev.sha256_bytes(r[pins["dataset"]["text_column"]].encode("utf-8"))
            for s in pins["dataset"]["splits"] for r in pq.read_table(inputs / "dataset" / s["path"]).to_pylist()]
    got = [r["text_sha256"] for r in rows]
    return [] if got == want else ["text_sha256 values do not match the pinned dataset rows"]


def cmd_verify(a) -> int:
    pins = ev.load_pins()
    failures, notes = ev.verify(Path(a.out), pins, expect_reference=a.expect_reference,
                                expect_unreviewed=a.expect_unreviewed, strict_source=a.strict_source,
                                sources=sources())
    if a.inputs and not failures:
        try:
            failures += deep_check(Path(a.inputs), Path(a.out), pins)
        except ev.PinMismatch as e:
            failures.append(f"input pins: {e}")
    for n in notes:
        print("note: " + n)
    if failures:
        for f in failures:
            print("MISMATCH: " + f, file=sys.stderr)
        return 1
    record = json.loads((Path(a.out) / ev.RECORD_FILE).read_text())
    print(json.dumps({"verify": "PASS", "false_alarms": record["results"]["false_alarms"], "n": record["results"]["n"],
                      "matches_reference": record["reference"]["matches_reference"],
                      "decision_digest_sha256": record["digests"]["decision_digest_sha256"],
                      "state": record["state"], "signed": record["signed"]}, sort_keys=True))
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch"); f.add_argument("--inputs", default="inputs"); f.set_defaults(fn=cmd_fetch)
    r = sub.add_parser("run"); r.add_argument("--inputs", default="inputs"); r.add_argument("--out", default="out")
    r.set_defaults(fn=cmd_run)
    v = sub.add_parser("verify"); v.add_argument("--out", default="out")
    v.add_argument("--inputs", default=None, help="also bind rows to the pinned dataset text (needs pyarrow)")
    v.add_argument("--expect-reference", action="store_true", help="fail unless counts equal the stated reference")
    v.add_argument("--expect-unreviewed", action="store_true", help="fail if any review field is filled")
    v.add_argument("--strict-source", action="store_true", help="fail if runner files differ from the record")
    v.set_defaults(fn=cmd_verify)
    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
