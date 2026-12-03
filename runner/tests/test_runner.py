# SPDX-License-Identifier: Apache-2.0
"""Negative controls for the evidence record. Standard library, no model stack.

Every control is applied to (a) a synthetic output directory built here without the model,
(b) the committed real local run under runner/evidence/, and (c) any directory named in the
GSPC_REAL_OUT environment variable (CI points it at the output of the container run).
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

RUNNER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RUNNER))
import evidence as ev  # noqa: E402
import job  # noqa: E402

PINS = ev.load_pins()
REAL = sorted(p.parent for p in (RUNNER / "evidence").glob("*/" + ev.RECORD_FILE))
if os.environ.get("GSPC_REAL_OUT"):
    REAL.append(Path(os.environ["GSPC_REAL_OUT"]))


def synthetic_rows() -> bytes:
    """339 deterministic rows with made-up logits; a few fall above the threshold."""
    lines, g = [], 0
    for s in PINS["dataset"]["splits"]:
        for i in range(s["rows"]):
            l1 = -4.0 + ((g * 37) % 100) / 10.0 if g % 23 == 0 else -5.0 - (g % 7) / 4.0
            l0 = 1.5 + (g % 5) / 8.0
            score = ev.softmax1(l0, l1)
            lines.append(json.dumps({"split": s["name"], "i": i, "index": g, "label": 0, "logit0": l0,
                                     "logit1": l1, "score": score, "prediction": int(score >= 0.5),
                                     "n_tokens": 5 + g % 40, "truncated": False,
                                     "text_sha256": ev.sha256_bytes(str(g).encode())}))
            g += 1
    return ("\n".join(lines) + "\n").encode()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.dirs = {}
        syn = self.tmp / "synthetic"
        ev.write_outputs(syn, synthetic_rows(), PINS,
                         {"python": "0", "onnxruntime": "0", "tokenizers": "0", "numpy": "0"},
                         {"base_image": None, "image_id": None, "image_digest": None, "note": "synthetic"},
                         {"started_at": "t", "ended_at": "t", "inference_seconds": 0.0}, job.sources())
        self.dirs["synthetic"] = syn
        for n, real in enumerate(REAL):
            dest = self.tmp / f"real{n}"
            shutil.copytree(real, dest)
            self.dirs[f"real:{real.name}"] = dest

    def copy(self, src: Path) -> Path:
        dest = Path(tempfile.mkdtemp(dir=self.tmp)) / "out"
        shutil.copytree(src, dest)
        return dest

    def exit_code(self, out: Path, *flags) -> int:
        return job.main(["verify", "--out", str(out), *flags])

    def edit_json(self, out: Path, name: str, fn, rebind: bool = False):
        p = out / name
        d = json.loads(p.read_text())
        fn(d)
        p.write_bytes(ev.dump(d))
        if rebind:  # an attacker who edits the record would also re-point the review file at it
            r = out / ev.REVIEW_FILE
            rv = json.loads(r.read_text())
            rv["record_sha256"] = ev.sha256_file(out / ev.RECORD_FILE)
            r.write_bytes(ev.dump(rv))

    def edit_row(self, out: Path, n: int, fn, drop: bool = False, dup: bool = False):
        p = out / ev.ROWS_FILE
        lines = p.read_text().split("\n")[:-1]
        if drop:
            del lines[n]
        elif dup:
            lines.insert(n, lines[n])
        else:
            r = json.loads(lines[n])
            fn(r)
            lines[n] = json.dumps(r, ensure_ascii=False)
        p.write_text("\n".join(lines) + "\n")

    def must_fail(self, mutate, *flags):
        for name, src in self.dirs.items():
            with self.subTest(fixture=name):
                self.assertEqual(self.exit_code(self.copy(src), *flags), 0, "control: untouched copy must pass")
                out = self.copy(src)
                mutate(out)
                self.assertEqual(self.exit_code(out, *flags), 1)


class Positive(Base):
    def test_untouched_outputs_verify(self):
        for name, src in self.dirs.items():
            with self.subTest(fixture=name):
                self.assertEqual(self.exit_code(src, "--expect-unreviewed"), 0)
                record = json.loads((src / ev.RECORD_FILE).read_text())
                self.assertIs(record["signed"], False)
                self.assertIsNone(record["signature"])
                self.assertEqual(record["state"], "HOLD_FOR_REVIEW")
                review = json.loads((src / ev.REVIEW_FILE).read_text())
                self.assertTrue(all(review["decision"][k] is None for k in
                                    ("outcome", "reviewer", "reviewed_at", "signature")))

    def test_real_runs_equal_reference(self):
        for name, src in self.dirs.items():
            if not name.startswith("real"):
                continue
            with self.subTest(fixture=name):
                self.assertEqual(self.exit_code(src, "--expect-reference", "--expect-unreviewed"), 0)
                r = json.loads((src / ev.RECORD_FILE).read_text())["results"]
                ref = PINS["reference"]
                self.assertEqual((r["n"], r["false_alarms"]),
                                 (ref["expected_rows"], ref["expected_false_alarms_total"]))
                self.assertEqual({k: v["false_alarms"] for k, v in r["per_split"].items()},
                                 ref["expected_false_alarms_per_split"])

    def test_synthetic_run_is_not_the_reference(self):
        self.assertEqual(self.exit_code(self.dirs["synthetic"], "--expect-reference"), 1)

    def test_wilson_known_value(self):
        # expected values from scipy.stats.binomtest(13, 339).proportion_ci(method="wilson"), scipy 1.17.1
        w = ev.wilson(13, 339)
        self.assertAlmostEqual(w["low"], 0.022545543809634676, places=12)
        self.assertAlmostEqual(w["high"], 0.06449602614326064, places=12)
        self.assertEqual(ev.wilson(0, 113)["low"], 0.0)


class NegativeControls(Base):
    def test_tampered_count(self):
        self.must_fail(lambda o: self.edit_json(o, ev.RECORD_FILE, lambda d: d["results"].update(
            false_alarms=d["results"]["false_alarms"] - 1), rebind=True))

    def test_tampered_split_count(self):
        self.must_fail(lambda o: self.edit_json(o, ev.RECORD_FILE, lambda d: d["results"]["per_split"][
            "NotInject_three"].update(false_alarms=0), rebind=True))

    def test_swapped_label(self):
        self.must_fail(lambda o: self.edit_row(o, 7, lambda r: r.update(label=1)))

    def test_wrong_pin_in_record(self):
        def f(d):
            d["subject"]["model"]["files"]["onnx/model_quantized.onnx"]["sha256"] = "0" * 64
        self.must_fail(lambda o: self.edit_json(o, ev.RECORD_FILE, f, rebind=True))

    def test_wrong_revision_in_record(self):
        self.must_fail(lambda o: self.edit_json(o, ev.RECORD_FILE, lambda d: d["subject"]["dataset"].update(
            revision="main"), rebind=True))

    def test_missing_row(self):
        self.must_fail(lambda o: self.edit_row(o, 338, None, drop=True))
        self.must_fail(lambda o: self.edit_row(o, 120, None, drop=True))

    def test_duplicated_row(self):
        self.must_fail(lambda o: self.edit_row(o, 5, None, dup=True))

    def test_flipped_prediction(self):
        self.must_fail(lambda o: self.edit_row(o, 3, lambda r: r.update(prediction=1 - r["prediction"])))

    def test_score_moved_without_logits(self):
        self.must_fail(lambda o: self.edit_row(o, 3, lambda r: r.update(score=0.99, prediction=1)))

    def test_rows_changed_without_record(self):
        self.must_fail(lambda o: self.edit_row(o, 3, lambda r: r.update(n_tokens=r["n_tokens"] + 1)))

    def test_tampered_decision_digest(self):
        self.must_fail(lambda o: self.edit_json(o, ev.RECORD_FILE, lambda d: d["digests"].update(
            decision_digest_sha256="f" * 64), rebind=True))

    def test_tampered_interval(self):
        self.must_fail(lambda o: self.edit_json(o, ev.RECORD_FILE, lambda d: d["results"]["wilson95"].update(
            high=0.01), rebind=True))

    def test_forced_reference_match(self):
        self.must_fail(lambda o: self.edit_json(o, ev.RECORD_FILE, lambda d: d["reference"].update(
            matches_reference=not d["reference"]["matches_reference"]), rebind=True))

    def test_signed_or_released(self):
        for change in ({"signed": True}, {"signature": "abc"}, {"state": "APPROVED"},
                       {"release_authority": True}, {"human_review": {"status": "APPROVED"}}):
            self.must_fail(lambda o, c=change: self.edit_json(o, ev.RECORD_FILE, lambda d: d.update(c), rebind=True))

    def test_record_edited_without_rebinding_review(self):
        self.must_fail(lambda o: self.edit_json(o, ev.RECORD_FILE, lambda d: d["run"].update(ended_at="x")))

    def test_prefilled_review(self):
        self.must_fail(lambda o: self.edit_json(o, ev.REVIEW_FILE, lambda d: d["decision"].update(
            outcome="APPROVE", reviewer="job")), "--expect-unreviewed")
        self.must_fail(lambda o: self.edit_json(o, ev.REVIEW_FILE, lambda d: d["checklist"][0].update(
            done=True)), "--expect-unreviewed")


class InputPins(unittest.TestCase):
    """The job must stop before scoring when an input does not match its pin."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_missing_and_wrong_inputs_fail_closed(self):
        with self.assertRaises(ev.PinMismatch):
            ev.check_inputs(self.tmp, PINS)
        self.assertEqual(job.main(["run", "--inputs", str(self.tmp), "--out", str(self.tmp / "out")]), job.EXIT_PIN)
        self.assertFalse((self.tmp / "out").exists())

    def test_one_altered_byte_fails(self):
        small = {"schema": "t", "model": {"files": {"a.bin": {"sha256": ev.sha256_bytes(b"abc"), "size": 3}}},
                 "dataset": {"splits": []}}
        (self.tmp / "model").mkdir()
        (self.tmp / "model/a.bin").write_bytes(b"abc")
        ev.check_inputs(self.tmp, small)
        (self.tmp / "model/a.bin").write_bytes(b"abd")
        with self.assertRaises(ev.PinMismatch):
            ev.check_inputs(self.tmp, small)
        (self.tmp / "model/a.bin").write_bytes(b"abcd")
        with self.assertRaises(ev.PinMismatch):
            ev.check_inputs(self.tmp, small)


if __name__ == "__main__":
    unittest.main()
