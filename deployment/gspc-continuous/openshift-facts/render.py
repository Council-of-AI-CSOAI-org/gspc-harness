"""Namespace-only OpenShift objects for the GSPC fact producers as UNSIGNED CANDIDATES (research only).

An immutable ConfigMap with the runner and the councilof-ai files pinned in producers.lock.json, one PVC for run outputs
and receipts, and two CronJobs rendered suspended. No Route, Service, RBAC, Secret, service-account token,
cluster-level object or listener. Nothing is signed or published.

    python3 render.py [--src DIR] > manifest.json

Each pinned file is read from DIR/<path> when --src is given, else fetched from raw.githubusercontent.com at the pinned
commit, and refused unless its SHA-256 matches the lock.
"""
import argparse, hashlib, json, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
IMAGE = "registry.access.redhat.com/ubi9/python-312@sha256:a35f8ad270a22b2e2ca01d7bd10919caeb540518b412354f2933b30d04e91423"
LABELS = {"app": "gspc-facts", "research": "true"}
PVC = "gspc-facts-data"
CRONJOBS = {  # name: (producer, schedule in UTC, pod deadline in seconds)
    "gspc-facts-financial": ("financial", "40 5 * * *", 1800),
    "gspc-facts-effect-binding": ("effect-binding", "20 6 2 * *", 900),
}
RAW = "https://raw.githubusercontent.com/{repo}/{commit}/{path}"


def key(path): return "src__" + path.replace("/", "__")


def sources(lock, src=None):
    out = {}
    for path, want in sorted(lock["files"].items()):
        if src:
            data = (Path(src) / path).read_bytes()
        else:
            with urllib.request.urlopen(RAW.format(repo=lock["repo"], commit=lock["commit"], path=path), timeout=60) as r:
                data = r.read()
        if hashlib.sha256(data).hexdigest() != want: raise SystemExit(f"SOURCE_DIGEST_MISMATCH {path}")
        out[path] = data.decode("utf-8")
    return out


def pod(cm, items, producer, deadline):
    c = {"name": "facts", "image": IMAGE, "command": ["python3", "/app/run_facts.py", "--producer", producer],
         "env": [{"name": "GSPC_IMAGE", "value": IMAGE}, {"name": "HOME", "value": "/tmp"},
                 {"name": "PYTHONDONTWRITEBYTECODE", "value": "1"}],
         "securityContext": {"allowPrivilegeEscalation": False, "readOnlyRootFilesystem": True, "capabilities": {"drop": ["ALL"]}},
         "resources": {"requests": {"cpu": "200m", "memory": "512Mi"}, "limits": {"cpu": "1", "memory": "1Gi"}},
         "volumeMounts": [{"name": "code", "mountPath": "/app", "readOnly": True},
                          {"name": "data", "mountPath": "/data"}, {"name": "tmp", "mountPath": "/tmp"}]}
    return {"restartPolicy": "Never", "automountServiceAccountToken": False, "enableServiceLinks": False,
            "activeDeadlineSeconds": deadline,
            "securityContext": {"runAsNonRoot": True, "seccompProfile": {"type": "RuntimeDefault"},
                                # keep the runner's read-only bits: no recursive group chmod on every mount
                                "fsGroupChangePolicy": "OnRootMismatch"},
            "containers": [c],
            "volumes": [{"name": "code", "configMap": {"name": cm, "defaultMode": 0o444, "items": items}},
                        {"name": "data", "persistentVolumeClaim": {"claimName": PVC}},
                        {"name": "tmp", "emptyDir": {"sizeLimit": "256Mi"}}]}


def render(lock, srcs, runner_text, lock_text):
    for path, want in lock["files"].items():
        if hashlib.sha256(srcs[path].encode("utf-8")).hexdigest() != want: raise SystemExit(f"SOURCE_DIGEST_MISMATCH {path}")
    data = {"run_facts.py": runner_text, "producers.lock.json": lock_text, **{key(p): srcs[p] for p in sorted(lock["files"])}}
    digest = hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    cm = "gspc-facts-" + digest[:12]
    items = [{"key": "run_facts.py", "path": "run_facts.py"}, {"key": "producers.lock.json", "path": "producers.lock.json"}]
    items += [{"key": key(p), "path": "src/" + p} for p in sorted(lock["files"])]
    meta = lambda name, extra=None: {"name": name, "labels": LABELS, **({"annotations": extra} if extra else {})}
    notes = {"csoai.org/source-bundle-sha256": digest, "csoai.org/councilof-ai-commit": lock["commit"],
             "csoai.org/scope": "unsigned candidate, research only, results stay on the namespace volume"}
    objs = [{"apiVersion": "v1", "kind": "ConfigMap", "metadata": meta(cm), "immutable": True, "data": data},
            {"apiVersion": "v1", "kind": "PersistentVolumeClaim", "metadata": meta(PVC),
             "spec": {"accessModes": ["ReadWriteOnce"], "resources": {"requests": {"storage": "2Gi"}}}}]
    for name, (producer, schedule, deadline) in CRONJOBS.items():
        labels = {**LABELS, "producer": producer}
        objs.append({"apiVersion": "batch/v1", "kind": "CronJob", "metadata": {**meta(name, notes), "labels": labels},
                     "spec": {"schedule": schedule, "timeZone": "Etc/UTC", "suspend": True, "concurrencyPolicy": "Forbid",
                              "startingDeadlineSeconds": 600, "successfulJobsHistoryLimit": 3, "failedJobsHistoryLimit": 3,
                              "jobTemplate": {"metadata": {"labels": labels}, "spec": {"backoffLimit": 0, "template": {
                                  "metadata": {"labels": labels}, "spec": pod(cm, items, producer, deadline)}}}}})
    return {"apiVersion": "v1", "kind": "List", "items": objs}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--src", help="a directory holding the pinned files at their repository paths")
    a = ap.parse_args()
    lock_text = (HERE / "producers.lock.json").read_text()
    lock = json.loads(lock_text)
    print(json.dumps(render(lock, sources(lock, a.src), (HERE / "run_facts.py").read_text(), lock_text), indent=2))


if __name__ == "__main__":
    main()
