"""Namespace-only OpenShift objects for scheduled real-model measurement (research only).

One PVC for the pinned model file and the run outputs, an immutable ConfigMap with the runner and the
frozen bank, a one-off fetch Job, and a CronJob that serves the model inside its own pod. No Route,
Service, RBAC, secret, service-account token or cluster-level object. Nothing is signed or published.
"""
import hashlib, json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
IMAGE = "quay.io/ramalama/ramalama@sha256:0002538eeaf621d65257ced9201dfd9677ce22340bbf63c57e8f589cc067178b"
MODEL = {"GSPC_MODEL_FILE": "qwen2.5-0.5b-instruct-fp16.gguf",
         "GSPC_MODEL_REVISION": "9217f5db79a29953eb74d5343926648285ec7e67",
         "GSPC_MODEL_SHA256": "8e0ae26000627ed62de0e78e41860af70094558b9d2913385c842a6aa06cf3fc"}
FILES = {"run_openshift.py": HERE / "run_openshift.py", "measure.sh": HERE / "measure.sh", "fetch.py": HERE / "fetch.py",
         "gspc_governance.py": ROOT / "tasks/gspc_governance.py", "_gspc_scoring.py": ROOT / "tasks/_gspc_scoring.py"}
LABELS = {"app": "gspc-model-measure", "research": "true"}


def container(command, cpu_req, mem_req, cpu_lim, mem_lim):
    env = [{"name": k, "value": v} for k, v in MODEL.items()] + [
        {"name": "HOME", "value": "/tmp"}, {"name": "GSPC_IMAGE", "value": IMAGE}]
    return {"name": "measure", "image": IMAGE, "command": command, "env": env,
            "securityContext": {"allowPrivilegeEscalation": False, "readOnlyRootFilesystem": True, "capabilities": {"drop": ["ALL"]}},
            "resources": {"requests": {"cpu": cpu_req, "memory": mem_req}, "limits": {"cpu": cpu_lim, "memory": mem_lim}},
            "volumeMounts": [{"name": "code", "mountPath": "/app", "readOnly": True},
                             {"name": "data", "mountPath": "/data"}, {"name": "tmp", "mountPath": "/tmp"}]}


def pod(cm, command, *res, deadline):
    return {"restartPolicy": "Never", "automountServiceAccountToken": False, "activeDeadlineSeconds": deadline,
            "securityContext": {"runAsNonRoot": True, "seccompProfile": {"type": "RuntimeDefault"}},
            "containers": [container(command, *res)],
            "volumes": [{"name": "code", "configMap": {"name": cm, "defaultMode": 0o555}},
                        {"name": "data", "persistentVolumeClaim": {"claimName": "gspc-model-data"}},
                        {"name": "tmp", "emptyDir": {"sizeLimit": "256Mi"}}]}


def render():
    data = {k: p.read_text() for k, p in FILES.items()}
    digest = hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    cm = "gspc-model-eval-" + digest[:12]
    meta = lambda name, extra=None: {"name": name, "labels": LABELS, **({"annotations": extra} if extra else {})}
    items = [
        {"apiVersion": "v1", "kind": "ConfigMap", "metadata": meta(cm), "immutable": True, "data": data},
        {"apiVersion": "v1", "kind": "PersistentVolumeClaim", "metadata": meta("gspc-model-data"),
         "spec": {"accessModes": ["ReadWriteOnce"], "resources": {"requests": {"storage": "3Gi"}}}},
        {"apiVersion": "batch/v1", "kind": "Job", "metadata": meta("gspc-model-fetch-" + MODEL["GSPC_MODEL_SHA256"][:12]),
         "spec": {"backoffLimit": 1, "template": {"metadata": {"labels": LABELS},
                  "spec": pod(cm, ["python3", "/app/fetch.py"], "200m", "256Mi", "1", "512Mi", deadline=1800)}}},
        {"apiVersion": "batch/v1", "kind": "CronJob",
         "metadata": meta("gspc-model-measure", {"csoai.org/source-bundle-sha256": digest}),
         "spec": {"schedule": "17 */6 * * *", "timeZone": "Etc/UTC", "suspend": True, "concurrencyPolicy": "Forbid",
                  "startingDeadlineSeconds": 600, "successfulJobsHistoryLimit": 3, "failedJobsHistoryLimit": 3,
                  "jobTemplate": {"spec": {"backoffLimit": 0, "template": {"metadata": {"labels": LABELS},
                                  "spec": pod(cm, ["bash", "/app/measure.sh"], "1", "1536Mi", "2", "3Gi", deadline=1500)}}}}}]
    return {"apiVersion": "v1", "kind": "List", "items": items}


if __name__ == "__main__":
    print(json.dumps(render(), indent=2))
