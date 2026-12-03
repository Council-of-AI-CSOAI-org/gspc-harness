# SPDX-License-Identifier: Apache-2.0
"""Render a namespace-scoped Kubernetes/OpenShift Job for the measurement runner.

Adapted from the manifest renderer in gspc-harness PR #16
(deployment/gspc-continuous/openshift/render.py at commit
38bf23817423e71c576bf9869fc8a69f0be06660): deterministic JSON, digest-pinned image,
non-root, no service-account token.

The Job is created suspended. It contains no Secret, Route, RBAC object, service-account
token or PersistentVolumeClaim. The image already holds the pinned inputs, so the pod needs
no network egress. Results are printed to the pod log and written to an emptyDir.

The image must be built from runner/Containerfile and stored in a registry the cluster can
read; pass it by digest:  python3 render.py --image REGISTRY/NAME@sha256:<64 hex>
"""
import argparse
import json
import re

PLACEHOLDER = "registry.invalid/replace-with-your-build/gspc-runner@sha256:" + "0" * 64
DIGEST_REF = re.compile(r"^[a-z0-9][a-z0-9._:/-]*@sha256:[0-9a-f]{64}$")


def render(image: str = PLACEHOLDER) -> dict:
    if not DIGEST_REF.match(image):
        raise ValueError("image must be referenced by digest: name@sha256:<64 hex>")
    labels = {"app": "gspc-runner-notinject", "research": "true"}
    container = {
        "name": "runner", "image": image, "imagePullPolicy": "IfNotPresent",
        "args": ["run", "--inputs", "/opt/app-root/inputs", "--out", "/out"],
        "env": [{"name": "HOME", "value": "/tmp"}, {"name": "GSPC_IMAGE_DIGEST", "value": image.split("@")[1]}],
        "securityContext": {"allowPrivilegeEscalation": False, "readOnlyRootFilesystem": True,
                            "runAsNonRoot": True, "capabilities": {"drop": ["ALL"]}},
        "resources": {"requests": {"cpu": "1", "memory": "1Gi"}, "limits": {"cpu": "2", "memory": "3Gi"}},
        "volumeMounts": [{"name": "out", "mountPath": "/out"}, {"name": "tmp", "mountPath": "/tmp"}],
    }
    pod = {"restartPolicy": "Never", "automountServiceAccountToken": False, "enableServiceLinks": False,
           "securityContext": {"runAsNonRoot": True, "seccompProfile": {"type": "RuntimeDefault"}},
           "containers": [container],
           "volumes": [{"name": "out", "emptyDir": {"sizeLimit": "64Mi"}},
                       {"name": "tmp", "emptyDir": {"sizeLimit": "64Mi"}}]}
    job = {"apiVersion": "batch/v1", "kind": "Job",
           "metadata": {"name": "gspc-runner-notinject", "labels": labels,
                        "annotations": {"csoai.org/state": "HOLD_FOR_REVIEW",
                                        "csoai.org/note": "Unsigned research candidate. Created suspended."}},
           "spec": {"suspend": True, "backoffLimit": 0, "completions": 1, "parallelism": 1,
                    "activeDeadlineSeconds": 1800,
                    "template": {"metadata": {"labels": labels}, "spec": pod}}}
    return {"apiVersion": "v1", "kind": "List", "items": [job]}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--image", default=PLACEHOLDER)
    print(json.dumps(render(p.parse_args().image), indent=2))
