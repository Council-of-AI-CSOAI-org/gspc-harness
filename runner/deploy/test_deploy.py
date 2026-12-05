# SPDX-License-Identifier: Apache-2.0
"""Offline checks of the CronJob manifests. Standard library, plus PyYAML when it is installed.

These tests read the manifests; nothing is applied to a cluster.
"""
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import render as rd  # noqa: E402
import evidence as ev  # noqa: E402
import job  # noqa: E402

try:
    import yaml  # PyYAML is optional: it gives an independent parse of the committed files
except ImportError:  # pragma: no cover
    yaml = None

FORBIDDEN_KINDS = {"Secret", "Route", "Ingress", "Role", "RoleBinding", "ClusterRole", "ClusterRoleBinding",
                   "ServiceAccount", "Service", "Namespace", "Deployment", "Job"}
FORBIDDEN_WORDS = ("secretKeyRef", "secretName", "envFrom", "imagePullSecrets", "serviceAccountName",
                   "serviceAccount\"", "hostPath", "hostNetwork", "hostPID", "hostIPC", "privileged", "runAsUser",
                   "configMap", "projected")
OK_IMAGE = "registry.example/ns/gspc-runner@sha256:" + "a" * 64
SANDBOX_CPU, SANDBOX_MEMORY = 3.0, 14 * 2 ** 30


def cpu(q: str) -> float:
    return int(q[:-1]) / 1000 if q.endswith("m") else float(q)


def mem(q: str) -> int:
    m = re.fullmatch(r"(\d+)(Ki|Mi|Gi)", q)
    return int(m.group(1)) * {"Ki": 2 ** 10, "Mi": 2 ** 20, "Gi": 2 ** 30}[m.group(2)]


class Manifests(unittest.TestCase):
    def setUp(self):
        self.objs = rd.objects()
        self.pvc, self.cron = self.objs["pvc.yaml"], self.objs["cronjob.yaml"]
        self.job = self.cron["spec"]["jobTemplate"]["spec"]
        self.pod = self.job["template"]["spec"]
        self.c = self.pod["containers"][0]

    def test_two_namespaced_objects_and_nothing_else(self):
        kinds = [o["kind"] for o in self.objs.values()]
        self.assertEqual(kinds, ["PersistentVolumeClaim", "CronJob"])
        self.assertFalse(FORBIDDEN_KINDS & set(kinds))
        for o in self.objs.values():
            self.assertNotIn("namespace", o["metadata"])  # applied to whatever namespace the member is in

    def test_created_suspended_and_never_overlapping(self):
        s = self.cron["spec"]
        self.assertIs(s["suspend"], True)
        self.assertEqual(s["concurrencyPolicy"], "Forbid")
        self.assertEqual(self.job["backoffLimit"], 0)
        self.assertEqual((self.job["completions"], self.job["parallelism"]), (1, 1))
        self.assertEqual(self.pod["restartPolicy"], "Never")
        self.assertEqual(self.cron["metadata"]["annotations"]["csoai.org/state"], "HOLD_FOR_REVIEW")

    def test_restricted_pod_security(self):
        self.assertIs(self.pod["securityContext"]["runAsNonRoot"], True)
        self.assertEqual(self.pod["securityContext"]["seccompProfile"], {"type": "RuntimeDefault"})
        self.assertIs(self.pod["automountServiceAccountToken"], False)
        self.assertEqual(len(self.pod["containers"]), 1)
        self.assertNotIn("initContainers", self.pod)
        sc = self.c["securityContext"]
        self.assertIs(sc["runAsNonRoot"], True)
        self.assertIs(sc["readOnlyRootFilesystem"], True)
        self.assertIs(sc["allowPrivilegeEscalation"], False)
        self.assertEqual(sc["capabilities"], {"drop": ["ALL"]})
        self.assertNotIn("fsGroup", self.pod["securityContext"])  # OpenShift assigns it from the namespace range

    def test_no_secrets_tokens_or_host_access(self):
        text = json.dumps(self.objs)
        for word in FORBIDDEN_WORDS:
            self.assertNotIn(word, text)
        self.assertEqual([sorted(v) for v in self.pod["volumes"]],
                         [["name", "persistentVolumeClaim"], ["emptyDir", "name"]])
        for e in self.c["env"]:
            self.assertTrue(set(e) == {"name", "value"} or e["valueFrom"] == {"fieldRef": {"fieldPath": "metadata.name"}})

    def test_resources_fit_a_3_core_14_gib_sandbox(self):
        r = self.c["resources"]
        self.assertEqual(set(r["requests"]), {"cpu", "memory"})
        self.assertEqual(set(r["limits"]), {"cpu", "memory"})
        self.assertLessEqual(cpu(r["requests"]["cpu"]), cpu(r["limits"]["cpu"]))
        self.assertLessEqual(mem(r["requests"]["memory"]), mem(r["limits"]["memory"]))
        self.assertLessEqual(cpu(r["limits"]["cpu"]), SANDBOX_CPU)
        self.assertLessEqual(mem(r["limits"]["memory"]), SANDBOX_MEMORY)
        self.assertEqual(mem(self.pvc["spec"]["resources"]["requests"]["storage"]), 2 ** 30)

    def test_output_goes_to_the_claim_in_a_per_run_directory(self):
        mounts = {m["name"]: m["mountPath"] for m in self.c["volumeMounts"]}
        self.assertEqual(mounts, {"out": "/out", "tmp": "/tmp"})
        claim = [v for v in self.pod["volumes"] if v["name"] == "out"][0]["persistentVolumeClaim"]["claimName"]
        self.assertEqual(claim, self.pvc["metadata"]["name"])
        self.assertEqual(self.pvc["spec"]["accessModes"], ["ReadWriteOnce"])
        self.assertEqual(self.c["args"], ["run", "--inputs", "/opt/app-root/inputs", "--out", "/out/$(RUN_NAME)"])
        self.assertIn({"name": "RUN_NAME", "valueFrom": {"fieldRef": {"fieldPath": "metadata.name"}}}, self.c["env"])

    def test_image_must_be_digest_pinned(self):
        self.assertEqual(self.c["image"], rd.PLACEHOLDER)
        for bad in ("quay.io/x/y:latest", "x/y", "x/y@sha256:abc", ""):
            with self.assertRaises(ValueError):
                rd.objects(bad)
        c = rd.objects(OK_IMAGE)["cronjob.yaml"]["spec"]["jobTemplate"]["spec"]["template"]["spec"]["containers"][0]
        self.assertEqual(c["image"], OK_IMAGE)
        self.assertIn({"name": "GSPC_IMAGE_DIGEST", "value": "sha256:" + "a" * 64}, c["env"])
        internal = "image-registry.openshift-image-registry.svc:5000/my-project/gspc-runner@sha256:" + "b" * 64
        self.assertEqual(rd.objects(internal)["cronjob.yaml"]["spec"]["jobTemplate"]["spec"]["template"]["spec"]
                         ["containers"][0]["image"], internal)

    def test_schedule_and_fs_group_options(self):
        self.assertEqual(rd.objects(schedule="0 4 1 * *")["cronjob.yaml"]["spec"]["schedule"], "0 4 1 * *")
        for bad in ("@daily", "* * * *", "0 4 1 * * *", "0 4 1 * $(x)"):
            with self.assertRaises(ValueError):
                rd.objects(schedule=bad)
        pod = rd.objects(fs_group=1001)["cronjob.yaml"]["spec"]["jobTemplate"]["spec"]["template"]["spec"]
        self.assertEqual(pod["securityContext"]["fsGroup"], 1001)
        for bad in (0, -1, "1001", True):
            with self.assertRaises(ValueError):
                rd.objects(fs_group=bad)


class CommittedFiles(unittest.TestCase):
    def test_render_is_deterministic_and_committed_copies_are_current(self):
        self.assertEqual(rd.render(), rd.render())
        for name, text in rd.render().items():
            self.assertEqual((HERE / name).read_text(encoding="utf-8"), text, name)

    def test_cli_writes_the_same_bytes(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        self.assertEqual(rd.main(["--out-dir", str(tmp)]), 0)
        for name in rd.FILES:
            self.assertEqual((tmp / name).read_bytes(), (HERE / name).read_bytes())

    def test_yaml_text_is_plain_block_style(self):
        for name in rd.FILES:
            text = (HERE / name).read_text(encoding="utf-8")
            self.assertNotIn("\t", text)
            self.assertTrue(text.endswith("\n") and not text.endswith("\n\n"))
            for line in text.splitlines():
                self.assertRegex(line, r"^( {2})*(- )?[A-Za-z][A-Za-z0-9_.\-/]*:( (true|false|\d+|\".*\"))?$|^( {2})*- \".*\"$")

    @unittest.skipIf(yaml is None, "PyYAML not installed: independent YAML parse not run here")
    def test_independent_yaml_parse_equals_the_objects(self):
        for name, obj in rd.objects().items():
            self.assertEqual(yaml.safe_load((HERE / name).read_text(encoding="utf-8")), obj, name)
        both = list(yaml.safe_load_all("---\n".join(rd.render(OK_IMAGE, "0 4 1 * *", 1001)[n] for n in rd.FILES)))
        self.assertEqual(both, list(rd.objects(OK_IMAGE, "0 4 1 * *", 1001).values()))


class PerRunDirectory(unittest.TestCase):
    """The CronJob passes --out /out/<pod name>: a directory that does not exist yet on the claim."""

    def test_job_code_creates_a_nested_out_directory_and_holds_for_review(self):
        pins = ev.load_pins()
        lines, g = [], 0
        for s in pins["dataset"]["splits"]:
            for i in range(s["rows"]):
                l0, l1 = 2.0, -3.0 - (g % 5) / 4.0
                score = ev.softmax1(l0, l1)
                lines.append(json.dumps({"split": s["name"], "i": i, "index": g, "label": 0, "logit0": l0, "logit1": l1,
                                         "score": score, "prediction": int(score >= 0.5), "n_tokens": 7,
                                         "truncated": False, "text_sha256": ev.sha256_bytes(str(g).encode())}))
                g += 1
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        out = tmp / "claim" / "gspc-runner-notinject-28900000-abcde"
        record = ev.write_outputs(out, ("\n".join(lines) + "\n").encode(), pins,
                                  {"python": "0", "onnxruntime": "0", "tokenizers": "0", "numpy": "0"},
                                  {"base_image": None, "image_id": None, "image_digest": "sha256:" + "a" * 64,
                                   "note": "synthetic"},
                                  {"started_at": "t", "ended_at": "t", "inference_seconds": 0.0}, job.sources())
        self.assertIs(record["signed"], False)
        self.assertEqual(record["state"], "HOLD_FOR_REVIEW")
        self.assertEqual(job.main(["verify", "--out", str(out), "--expect-unreviewed"]), 0)
        with self.assertRaises(FileExistsError):  # a second run cannot overwrite an earlier one
            ev.write_outputs(out, b"", pins, {}, {}, {}, {})


if __name__ == "__main__":
    unittest.main()
