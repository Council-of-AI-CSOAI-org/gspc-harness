# SPDX-License-Identifier: Apache-2.0
"""Render the manifests for running the measurement job as a CronJob in a restricted namespace.

Two objects, both namespace-scoped: a PersistentVolumeClaim for the outputs and a CronJob that is
created suspended. No Secret, ServiceAccount, RBAC object, Route, Service or service-account token.
The pod runs non-root with a read-only root filesystem and all capabilities dropped, and it needs no
network: the image already holds the pinned model and dataset.

Each run writes to its own directory on the claim, /out/<pod name>, because the job refuses to
overwrite an existing record. Every record is unsigned and in HOLD_FOR_REVIEW; the job never signs,
publishes or uploads.

The image must be built from runner/Containerfile into a registry the cluster can read and is given
by digest:

  python3 render.py --image REGISTRY/NAMESPACE/gspc-runner@sha256:<64 hex> --out-dir .
  python3 render.py --image ... | oc apply -f -

Uses the Python standard library alone. Follows runner/openshift/render.py (same placeholder, same digest rule).
These manifests have been validated offline against the Kubernetes JSON schemas. They have not been
applied to a cluster.
"""
import argparse
import json
import re
import sys
from pathlib import Path

PLACEHOLDER = "registry.invalid/replace-with-your-build/gspc-runner@sha256:" + "0" * 64
DIGEST_REF = re.compile(r"^[a-z0-9][a-z0-9._:/-]*@sha256:[0-9a-f]{64}$")
CRON_FIELD = re.compile(r"^[0-9*/,-]+$")
KEY = re.compile(r"^[A-Za-z][A-Za-z0-9_.\-/]*$")
NAME, CLAIM = "gspc-runner-notinject", "gspc-runner-out"
FILES = ("pvc.yaml", "cronjob.yaml")


def objects(image: str = PLACEHOLDER, schedule: str = "17 3 * * 1", fs_group=None) -> dict:
    """Return {file name: object}. fs_group is for plain Kubernetes; leave it unset on OpenShift."""
    if not DIGEST_REF.match(image):
        raise ValueError("image must be referenced by digest: name@sha256:<64 hex>")
    fields = schedule.split(" ")
    if len(fields) != 5 or not all(CRON_FIELD.match(f) for f in fields):
        raise ValueError("schedule must be five cron fields of digits and * / , -")
    if fs_group is not None and (type(fs_group) is not int or fs_group < 1):
        raise ValueError("fs_group must be a positive integer")
    labels = {"app": NAME, "research": "true"}
    pvc = {
        "apiVersion": "v1", "kind": "PersistentVolumeClaim",
        "metadata": {"name": CLAIM, "labels": labels},
        "spec": {"accessModes": ["ReadWriteOnce"], "resources": {"requests": {"storage": "1Gi"}}},
    }
    container = {
        "name": "runner", "image": image, "imagePullPolicy": "IfNotPresent",
        "args": ["run", "--inputs", "/opt/app-root/inputs", "--out", "/out/$(RUN_NAME)"],
        "env": [
            {"name": "HOME", "value": "/tmp"},
            {"name": "GSPC_IMAGE_DIGEST", "value": image.split("@")[1]},
            {"name": "RUN_NAME", "valueFrom": {"fieldRef": {"fieldPath": "metadata.name"}}},
        ],
        "securityContext": {"allowPrivilegeEscalation": False, "readOnlyRootFilesystem": True,
                            "runAsNonRoot": True, "capabilities": {"drop": ["ALL"]}},
        "resources": {"requests": {"cpu": "1", "memory": "1536Mi"}, "limits": {"cpu": "2", "memory": "3Gi"}},
        "volumeMounts": [{"name": "out", "mountPath": "/out"}, {"name": "tmp", "mountPath": "/tmp"}],
    }
    pod_security = {"runAsNonRoot": True, "seccompProfile": {"type": "RuntimeDefault"}}
    if fs_group is not None:
        pod_security["fsGroup"] = fs_group
    pod = {
        "restartPolicy": "Never", "automountServiceAccountToken": False, "enableServiceLinks": False,
        "securityContext": pod_security,
        "containers": [container],
        "volumes": [{"name": "out", "persistentVolumeClaim": {"claimName": CLAIM}},
                    {"name": "tmp", "emptyDir": {"sizeLimit": "64Mi"}}],
    }
    cron = {
        "apiVersion": "batch/v1", "kind": "CronJob",
        "metadata": {"name": NAME, "labels": labels,
                     "annotations": {"csoai.org/state": "HOLD_FOR_REVIEW",
                                     "csoai.org/note": "Unsigned research candidate. Created suspended."}},
        "spec": {
            "schedule": schedule, "timeZone": "Etc/UTC", "suspend": True, "concurrencyPolicy": "Forbid",
            "startingDeadlineSeconds": 600, "successfulJobsHistoryLimit": 3, "failedJobsHistoryLimit": 3,
            "jobTemplate": {
                "metadata": {"labels": labels},
                "spec": {"backoffLimit": 0, "completions": 1, "parallelism": 1, "activeDeadlineSeconds": 1800,
                         "template": {"metadata": {"labels": labels}, "spec": pod}},
            },
        },
    }
    return {"pvc.yaml": pvc, "cronjob.yaml": cron}


def _scalar(v) -> str:
    if v is True:
        return "true"
    if v is False:
        return "false"
    if type(v) is int:
        return str(v)
    if type(v) is str:
        return json.dumps(v)  # a JSON string is a valid YAML double-quoted scalar
    raise TypeError(f"unsupported value {v!r}")


def _lines(v, depth: int) -> list:
    pad = "  " * depth
    if isinstance(v, dict):
        out = []
        for k, x in v.items():
            if not KEY.match(k):
                raise ValueError(f"unsupported key {k!r}")
            if isinstance(x, (dict, list)) and x:
                out.append(f"{pad}{k}:")
                out.extend(_lines(x, depth + 1))
            else:
                out.append(f"{pad}{k}: " + ("{}" if x == {} else "[]" if x == [] else _scalar(x)))
        return out
    out = []
    for x in v:
        if isinstance(x, dict) and x:
            block = _lines(x, depth + 1)
            out.append(pad + "- " + block[0][len(pad) + 2:])
            out.extend(block[1:])
        elif isinstance(x, (dict, list)):
            raise TypeError("nested or empty collections inside a list are not used here")
        else:
            out.append(pad + "- " + _scalar(x))
    return out


def to_yaml(obj: dict) -> str:
    return "\n".join(_lines(obj, 0)) + "\n"


def render(image: str = PLACEHOLDER, schedule: str = "17 3 * * 1", fs_group=None) -> dict:
    """Return {file name: YAML text}."""
    return {name: to_yaml(obj) for name, obj in objects(image, schedule, fs_group).items()}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--image", default=PLACEHOLDER)
    p.add_argument("--schedule", default="17 3 * * 1", help="five cron fields, UTC (default: Mondays 03:17)")
    p.add_argument("--fs-group", type=int, default=None,
                   help="plain Kubernetes: group that owns the claim; leave unset on OpenShift")
    p.add_argument("--out-dir", type=Path, default=None, help="write pvc.yaml and cronjob.yaml here")
    a = p.parse_args(argv)
    texts = render(a.image, a.schedule, a.fs_group)
    if a.out_dir is None:
        sys.stdout.write("---\n".join(texts[n] for n in FILES))
    else:
        a.out_dir.mkdir(parents=True, exist_ok=True)
        for n in FILES:
            (a.out_dir / n).write_text(texts[n], encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
