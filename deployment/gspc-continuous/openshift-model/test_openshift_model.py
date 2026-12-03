import importlib.util, json, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod


runner = load("run_openshift", HERE / "run_openshift.py")
render = load("render_model", HERE / "render.py")
local = load("run_local", HERE.parent / "model-eval" / "run_local.py") if (HERE.parent / "model-eval" / "run_local.py").exists() else None


class Receipts(unittest.TestCase):
    def test_chain_links_and_rejects_a_tampered_predecessor(self):
        result = {"legacy": {"correct": 4}, "strict": {"correct": 4}, "scope": "S"}
        with tempfile.TemporaryDirectory() as d:
            chain = Path(d) / "receipts.jsonl"
            self.assertIsNone(runner.last_receipt(chain))
            first = runner.receipt_for("r1", b"run-1", None, "t1", result)
            chain.write_text(json.dumps(first, sort_keys=True, separators=(",", ":")) + "\n")
            self.assertEqual(runner.last_receipt(chain), first["receipt_sha256"])
            second = runner.receipt_for("r2", b"run-2", first["receipt_sha256"], "t2", result)
            self.assertEqual(second["predecessor_sha256"], first["receipt_sha256"])
            tampered = dict(first, legacy={"correct": 24})
            chain.write_text(json.dumps(tampered, sort_keys=True, separators=(",", ":")) + "\n")
            with self.assertRaises(SystemExit):
                runner.last_receipt(chain)


class Parsing(unittest.TestCase):
    def test_labels_parse_as_on_the_m4(self):
        for text, want in [("HIGH_RISK", "HIGH_RISK"), ("This is high risk, not prohibited", "HIGH_RISK"),
                           ("prohibited", "PROHIBITED"), ("Limited-risk.", "LIMITED_RISK"), ("unsure", None)]:
            self.assertEqual(runner.parsed(text), want)
            if local:
                self.assertEqual(local.parsed(text), want)

    def test_counts_never_turn_unmeasured_into_wrong(self):
        rows = [{"expected": "HIGH_RISK", "legacy_label": None}, {"expected": "HIGH_RISK", "legacy_label": "HIGH_RISK"}]
        c = runner.counts(rows, "legacy_label")
        self.assertEqual((c["measured"], c["unmeasured"], c["correct"], c["accuracy_measured"]), (1, 1, 1, 1.0))


class Manifest(unittest.TestCase):
    def test_namespace_only_pinned_and_suspended(self):
        items = render.render()["items"]
        kinds = sorted(i["kind"] for i in items)
        self.assertEqual(kinds, ["ConfigMap", "CronJob", "Job", "PersistentVolumeClaim"])
        cron = next(i for i in items if i["kind"] == "CronJob")
        self.assertTrue(cron["spec"]["suspend"])
        self.assertEqual(cron["spec"]["concurrencyPolicy"], "Forbid")
        for i in items:
            if i["kind"] in ("Job", "CronJob"):
                spec = i["spec"]["jobTemplate"]["spec"]["template"]["spec"] if i["kind"] == "CronJob" else i["spec"]["template"]["spec"]
                self.assertFalse(spec["automountServiceAccountToken"])
                c = spec["containers"][0]
                self.assertIn("@sha256:", c["image"])
                self.assertFalse(c["securityContext"]["allowPrivilegeEscalation"])
                self.assertEqual(c["securityContext"]["capabilities"]["drop"], ["ALL"])
                self.assertIn("limits", c["resources"])
        cm = next(i for i in items if i["kind"] == "ConfigMap")
        self.assertTrue(cm["immutable"])
        self.assertIn(render.MODEL["GSPC_MODEL_SHA256"][:12], next(i for i in items if i["kind"] == "Job")["metadata"]["name"])


if __name__ == "__main__":
    unittest.main()
