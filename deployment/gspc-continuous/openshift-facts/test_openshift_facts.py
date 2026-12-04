import contextlib, hashlib, importlib.util, io, json, os, re, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod


runner = load("run_facts", HERE / "run_facts.py")
render = load("render_facts", HERE / "render.py")
NINE = {"provenance-controls", "reserve-attestation", "regulatory-framework", "distribution-integrity", "custody-disclosure",
        "ai-adoption-components", "labour-components", "humanoid-labour-index", "effect-binding"}


def sha(b): return hashlib.sha256(b).hexdigest()


def line(r): return json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n"


class Receipts(unittest.TestCase):
    def add(self, runs, run_id, prev, body=b"run"):
        (runs / run_id).mkdir(); (runs / run_id / "run.json").write_bytes(body)
        r = runner.receipt_for({"run_id": run_id, "predecessor_sha256": prev, "run_file_sha256": sha(body), "state": "COMPLETED"})
        with (runs / "receipts.jsonl").open("a") as f: f.write(line(r))
        return r

    def test_chain_links_and_rejects_a_tampered_predecessor(self):
        with tempfile.TemporaryDirectory() as d:
            runs = Path(d); chain = runs / "receipts.jsonl"
            self.assertIsNone(runner.verify_chain(chain, runs))
            first = self.add(runs, "financial-20261204T054000Z", None)
            self.assertEqual(runner.verify_chain(chain, runs), first["receipt_sha256"])
            second = self.add(runs, "effect-binding-20261204T062000Z", first["receipt_sha256"])
            self.assertEqual(second["predecessor_sha256"], first["receipt_sha256"])
            self.assertEqual(runner.verify_chain(chain, runs), second["receipt_sha256"])
            lines = chain.read_text().splitlines()
            chain.write_text(line(dict(json.loads(lines[0]), state="PRODUCER_FAILED")) + lines[1] + "\n")
            with self.assertRaises(SystemExit):
                runner.verify_chain(chain, runs)

    def test_a_dropped_receipt_breaks_the_link(self):
        with tempfile.TemporaryDirectory() as d:
            runs = Path(d); chain = runs / "receipts.jsonl"
            a = self.add(runs, "financial-20261204T054000Z", None)
            b = self.add(runs, "financial-20261205T054000Z", a["receipt_sha256"])
            self.add(runs, "financial-20261206T054000Z", b["receipt_sha256"])
            lines = chain.read_text().splitlines()
            chain.write_text(lines[0] + "\n" + lines[2] + "\n")
            with self.assertRaises(SystemExit):
                runner.verify_chain(chain, runs)

    def test_a_changed_predecessor_run_file_stops_the_run(self):
        with tempfile.TemporaryDirectory() as d:
            runs = Path(d)
            self.add(runs, "financial-20261204T054000Z", None, b"original")
            (runs / "financial-20261204T054000Z" / "run.json").write_bytes(b"edited")
            with self.assertRaises(SystemExit):
                runner.verify_chain(runs / "receipts.jsonl", runs)


class Arguments(unittest.TestCase):
    def test_each_producer_has_one_fixed_command_line_inside_the_scratch_tree(self):
        tree = Path("/tmp/work/financial-20261204T054000Z/tree")
        self.assertEqual(runner.plan("financial", tree),
                         [sys.executable, str(tree / "scripts/grade_financial_ledgers.py"), "--gspc-facts", "--facts-only"])
        self.assertEqual(runner.plan("effect-binding", tree),
                         [sys.executable, str(tree / "scripts/effect-binding/probe_listed.py"), "--out", str(tree / "out/effect-binding")])
        for producer in runner.PRODUCERS:
            cmd = runner.plan(producer, tree)
            self.assertFalse({"--dry-run", "--banks-only", "--list", "--only"} & set(cmd))
            self.assertTrue(all(c.startswith(str(tree)) for c in cmd[1:] if c.startswith("/")))

    def test_no_other_argument_reaches_a_producer(self):
        for argv in ([], ["--producer", "governance"], ["--producer", "financial", "--dry-run"],
                     ["--producer", "financial", "--verify"], ["--producer", "financial", "--", "--banks-only"]):
            with self.subTest(argv=argv), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as cm:
                runner.main(argv)
            self.assertEqual(cm.exception.code, 2)
        with self.assertRaises(KeyError):
            runner.plan("governance", Path("/tmp/t"))


FAKE_FINANCIAL = """import json, os, sys
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for sub, axes in (("public/interop", ("provenance-controls", "governance")), ("dist/client/interop", ("provenance-controls",))):
    os.makedirs(os.path.join(root, sub), exist_ok=True)
    for axis in axes:
        with open(os.path.join(root, sub, "financial-measure-run-%s.json" % axis), "w") as f:
            json.dump({"axis": axis, "status": "MEASURED", "n": 6, "argv": sys.argv[1:]}, f)
print("fake facts ok")
"""
FAKE_EB = """import json, os, sys
out = sys.argv[sys.argv.index("--out") + 1]
os.makedirs(out, exist_ok=True)
with open(os.path.join(out, "listed-probe-run.json"), "w") as f:
    json.dump({"rows": [{"id": "x", "state": "RESPONDED", "effect_binding_status": "UNMEASURED"}], "argv": sys.argv[1:]}, f)
"""


class Wrapper(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); d = Path(self.tmp.name)
        self.app, self.data = d / "app", d / "data"
        self.files = {"scripts/grade_financial_ledgers.py": FAKE_FINANCIAL, "scripts/effect-binding/probe_listed.py": FAKE_EB}
        lock = {"repo": "CSOAI-ORG/councilof-ai", "commit": "a" * 40, "files": {p: sha(t.encode()) for p, t in self.files.items()},
                "families": {"financial": {"files": ["scripts/grade_financial_ledgers.py"]},
                             "effect-binding": {"files": ["scripts/effect-binding/probe_listed.py"]}}}
        for p, t in self.files.items():
            (self.app / "src" / p).parent.mkdir(parents=True, exist_ok=True); (self.app / "src" / p).write_text(t)
        (self.app / "producers.lock.json").write_text(json.dumps(lock))
        self.held = set(runner.STATIC_HELD)
        for name, value in (("APP", self.app), ("DATA", self.data), ("WORK", d / "work"),
                            ("holds", lambda: (set(self.held), "test", "2026-11-22"))):
            patcher = mock.patch.object(runner, name, value); patcher.start(); self.addCleanup(patcher.stop)
        self.addCleanup(self.tmp.cleanup)

    def go(self, *argv):
        with contextlib.redirect_stdout(io.StringIO()):
            return runner.main(list(argv))

    def receipts(self):
        return [json.loads(l) for l in (self.data / "runs/receipts.jsonl").read_text().splitlines()]

    def test_outputs_land_on_the_volume_write_once_and_held_axes_are_not_kept(self):
        self.assertEqual(self.go("--producer", "financial"), 0)
        (r,) = self.receipts(); run_dir = self.data / "runs" / r["run_id"]
        rec = json.loads((run_dir / "run.json").read_text())
        self.assertEqual(rec["state"], "COMPLETED")
        self.assertEqual(rec["command"], [Path(sys.executable).name, "<tree>/scripts/grade_financial_ledgers.py",
                                          "--gspc-facts", "--facts-only"])
        kept = {o["path"] for o in rec["outputs"]}
        self.assertEqual(kept, {"public/interop/financial-measure-run-provenance-controls.json",
                                "dist/client/interop/financial-measure-run-provenance-controls.json"})
        self.assertEqual([w["path"] for w in rec["holds"]["withheld_outputs"]], ["public/interop/financial-measure-run-governance.json"])
        self.assertFalse((run_dir / "outputs/public/interop/financial-measure-run-governance.json").exists())
        stored = run_dir / "outputs/public/interop/financial-measure-run-provenance-controls.json"
        self.assertEqual(json.loads(stored.read_text())["argv"], ["--gspc-facts", "--facts-only"])
        twin = run_dir / "outputs/dist/client/interop/financial-measure-run-provenance-controls.json"
        self.assertEqual(stored.stat().st_ino, twin.stat().st_ino)
        self.assertEqual(stored.stat().st_mode & 0o222, 0)
        with self.assertRaises(FileExistsError):
            with stored.open("xb"): pass
        # the producer wrote into the scratch tree, never next to the pinned sources
        self.assertEqual(sorted(p.relative_to(self.app / "src").as_posix() for p in (self.app / "src").rglob("*") if p.is_file()),
                         sorted(self.files))
        self.assertEqual(r["source"], {"repo": "CSOAI-ORG/councilof-ai", "commit": "a" * 40,
                                       "files_sha256": {"scripts/grade_financial_ledgers.py": sha(FAKE_FINANCIAL.encode())}})
        self.assertEqual((r["signature"], r["publication"], r["predecessor_sha256"]), ("NOT_ISSUED", "NOT_PUBLISHED", None))
        self.assertEqual(r["axes"], {"provenance-controls": {"status": "MEASURED", "n": 6}})

    def test_runs_chain_and_verify_catches_an_edited_output(self):
        self.assertEqual(self.go("--producer", "financial"), 0)
        self.assertEqual(self.go("--producer", "effect-binding"), 0)
        first, second = self.receipts()
        self.assertEqual(second["predecessor_sha256"], first["receipt_sha256"])
        self.assertEqual(second["axes"], {"effect-binding": {"status": "UNMEASURED", "n": 1}})
        self.assertEqual(self.go("--verify"), 0)
        out = self.data / "runs" / second["run_id"] / "outputs/out/effect-binding/listed-probe-run.json"
        out.chmod(0o644); out.write_text("{}")
        self.assertEqual(self.go("--verify"), 1)

    def test_a_held_axis_is_not_run_and_a_changed_source_is_refused(self):
        self.held.add("effect-binding")
        self.assertEqual(self.go("--producer", "effect-binding"), 0)
        (r,) = self.receipts()
        self.assertEqual((r["state"], r["outputs"]), ("HELD_NOT_RUN", 0))
        (self.app / "src/scripts/grade_financial_ledgers.py").write_text(FAKE_FINANCIAL + "# edited\n")
        with self.assertRaises(SystemExit) as cm:
            self.go("--producer", "financial")
        self.assertIn("SOURCE_DIGEST_MISMATCH", str(cm.exception.code))


class Manifest(unittest.TestCase):
    SRCS = {"scripts/grade_financial_ledgers.py": "print(1)\n", "public/interop/list.json": "{}\n"}

    def lock(self):
        return {"repo": "CSOAI-ORG/councilof-ai", "commit": "b" * 40, "files": {p: sha(t.encode()) for p, t in self.SRCS.items()},
                "families": {"financial": {"files": ["scripts/grade_financial_ledgers.py"]},
                             "effect-binding": {"files": ["public/interop/list.json"]}}}

    def test_namespace_only_pinned_suspended_and_small(self):
        lock = self.lock(); items = render.render(lock, dict(self.SRCS), "runner", json.dumps(lock))["items"]
        self.assertEqual(sorted(i["kind"] for i in items), ["ConfigMap", "CronJob", "CronJob", "PersistentVolumeClaim"])
        for i in items:
            self.assertNotIn("namespace", i["metadata"])
            self.assertTrue(i["metadata"]["name"].startswith("gspc-facts-"))  # never one of the namespace's existing objects
        cm = next(i for i in items if i["kind"] == "ConfigMap")
        self.assertTrue(cm["immutable"])
        self.assertEqual(next(i for i in items if i["kind"] == "PersistentVolumeClaim")["metadata"]["name"], "gspc-facts-data")
        crons = {i["metadata"]["name"]: i for i in items if i["kind"] == "CronJob"}
        self.assertEqual({n: c["spec"]["schedule"] for n, c in crons.items()},
                         {"gspc-facts-financial": "40 5 * * *", "gspc-facts-effect-binding": "20 6 2 * *"})
        for c in crons.values():
            s = c["spec"]
            self.assertEqual((s["suspend"], s["concurrencyPolicy"], s["timeZone"]), (True, "Forbid", "Etc/UTC"))
            pod = s["jobTemplate"]["spec"]["template"]["spec"]
            self.assertFalse(pod["automountServiceAccountToken"])
            self.assertTrue(pod["securityContext"]["runAsNonRoot"])
            self.assertEqual(pod["securityContext"]["fsGroupChangePolicy"], "OnRootMismatch")
            self.assertFalse({"hostNetwork", "hostPID", "hostIPC", "serviceAccountName", "nodeName"} & set(pod))
            for v in pod["volumes"]:
                kind = (set(v) - {"name"}).pop()
                self.assertIn(kind, {"configMap", "persistentVolumeClaim", "emptyDir"})
                if kind == "persistentVolumeClaim": self.assertEqual(v[kind]["claimName"], "gspc-facts-data")
                if kind == "configMap": self.assertEqual(v[kind]["name"], cm["metadata"]["name"])
            (ctr,) = pod["containers"]
            self.assertRegex(ctr["image"], r"@sha256:[0-9a-f]{64}$")
            sc = ctr["securityContext"]
            self.assertEqual((sc["allowPrivilegeEscalation"], sc["readOnlyRootFilesystem"], sc["capabilities"]["drop"]),
                             (False, True, ["ALL"]))
            self.assertNotIn("privileged", sc)
            self.assertEqual(ctr["resources"]["requests"], {"cpu": "200m", "memory": "512Mi"})
            self.assertIn("limits", ctr["resources"])
            self.assertNotIn("envFrom", ctr)
            for e in ctr["env"]:
                self.assertEqual(set(e), {"name", "value"})
                self.assertNotRegex(e["name"], r"(?i)token|secret|password|key")
            self.assertEqual(ctr["command"][:3], ["python3", "/app/run_facts.py", "--producer"])
        spec_text = json.dumps([i for i in items if i["kind"] != "ConfigMap"])
        self.assertFalse(re.search(r"secretKeyRef|serviceAccountToken|hostPath|Route|ClusterRole", spec_text))

    def test_every_pinned_file_is_mounted_and_a_changed_byte_is_refused(self):
        lock = self.lock(); items = render.render(lock, dict(self.SRCS), "runner", json.dumps(lock))["items"]
        cron = next(i for i in items if i["kind"] == "CronJob")
        vol = cron["spec"]["jobTemplate"]["spec"]["template"]["spec"]["volumes"][0]["configMap"]
        self.assertEqual({i["path"] for i in vol["items"]},
                         {"run_facts.py", "producers.lock.json"} | {"src/" + p for p in self.SRCS})
        with self.assertRaises(SystemExit):
            render.render(lock, dict(self.SRCS, **{"public/interop/list.json": "{\"x\":1}\n"}), "runner", json.dumps(lock))


class Lock(unittest.TestCase):
    def test_the_lock_pins_one_commit_and_only_the_nine_unheld_axes(self):
        lock = json.loads((HERE / "producers.lock.json").read_text())
        self.assertRegex(lock["commit"], r"^[0-9a-f]{40}$")
        self.assertEqual(set(lock["families"]), set(runner.PRODUCERS))
        for name, family in lock["families"].items():
            self.assertIn(runner.PRODUCERS[name]["entry"], family["files"])
            for p in family["files"]:
                self.assertRegex(lock["files"][p], r"^[0-9a-f]{64}$")
        axes = set().union(*(p["axes"] for p in runner.PRODUCERS.values()))
        self.assertEqual(axes, NINE)
        self.assertFalse(axes & runner.STATIC_HELD)


if __name__ == "__main__":
    unittest.main()
