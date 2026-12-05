# SPDX-License-Identifier: Apache-2.0
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render import PLACEHOLDER, render  # noqa: E402

FORBIDDEN_KINDS = {"Secret", "Route", "Ingress", "Role", "RoleBinding", "ClusterRole", "ClusterRoleBinding",
                   "ServiceAccount", "Service", "PersistentVolumeClaim"}


class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.m = render()
        self.job = self.m["items"][0]
        self.pod = self.job["spec"]["template"]["spec"]
        self.c = self.pod["containers"][0]

    def test_one_suspended_job_and_nothing_else(self):
        self.assertEqual([i["kind"] for i in self.m["items"]], ["Job"])
        self.assertFalse(FORBIDDEN_KINDS & {i["kind"] for i in self.m["items"]})
        self.assertIs(self.job["spec"]["suspend"], True)
        self.assertEqual(self.job["spec"]["backoffLimit"], 0)

    def test_non_root_no_token_no_privilege(self):
        self.assertIs(self.pod["automountServiceAccountToken"], False)
        self.assertIs(self.pod["securityContext"]["runAsNonRoot"], True)
        sc = self.c["securityContext"]
        self.assertIs(sc["runAsNonRoot"], True)
        self.assertIs(sc["readOnlyRootFilesystem"], True)
        self.assertIs(sc["allowPrivilegeEscalation"], False)
        self.assertEqual(sc["capabilities"]["drop"], ["ALL"])

    def test_resource_limits_and_no_secret_references(self):
        self.assertEqual(set(self.c["resources"]["limits"]), {"cpu", "memory"})
        self.assertEqual(set(self.c["resources"]["requests"]), {"cpu", "memory"})
        text = json.dumps(self.m)
        for word in ("secretKeyRef", "secretName", "envFrom", "hostPath", "hostNetwork", "privileged"):
            self.assertNotIn(word, text)
        self.assertTrue(all(set(v) == {"name", "emptyDir"} for v in self.pod["volumes"]))

    def test_image_must_be_digest_pinned(self):
        self.assertEqual(self.c["image"], PLACEHOLDER)
        for bad in ("quay.io/x/y:latest", "x/y", "x/y@sha256:abc"):
            with self.assertRaises(ValueError):
                render(bad)
        ok = "registry.example/ns/gspc-runner@sha256:" + "a" * 64
        self.assertEqual(render(ok)["items"][0]["spec"]["template"]["spec"]["containers"][0]["image"], ok)

    def test_deterministic_and_committed_copy_is_current(self):
        self.assertEqual(render(), render())
        committed = json.loads((Path(__file__).with_name("job.json")).read_text())
        self.assertEqual(committed, render())


if __name__ == "__main__":
    unittest.main()
