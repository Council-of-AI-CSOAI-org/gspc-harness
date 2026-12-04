"""Namespace-only OpenShift CronJob candidate. No secrets, routes or cluster-admin objects.
Suspend until the operator has verified PVC admission, egress and manual job receipts.
"""
import hashlib,json
from pathlib import Path
P=Path(__file__).resolve().parents[1]
IMAGE="registry.access.redhat.com/ubi9/nodejs-22@sha256:34fd500ecdf97c05416d23f85089e7b3ba55c6468ab3c97f54262a458c675524"
FILES={"run-once.mjs":"run-once.mjs","reconcile.mjs":"edge/reconcile.mjs","receiver-core.mjs":"edge/receiver-core.mjs","manifest.mjs":"edge/manifest.mjs","reports.mjs":"edge/reports.mjs","specialists.mjs":"edge/specialists.mjs","memory.mjs":"edge/memory.mjs","review.mjs":"edge/review.mjs"}
def render():
    data={k:(P/v).read_text() for k,v in FILES.items()}
    digest=hashlib.sha256(json.dumps(data,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    name="gspc-continuous-"+digest[:12]
    labels={"app":"gspc-continuous-research","research":"true"}
    cm={"apiVersion":"v1","kind":"ConfigMap","metadata":{"name":name,"labels":labels},"immutable":True,"data":data}
    pvc={"apiVersion":"v1","kind":"PersistentVolumeClaim","metadata":{"name":"gspc-continuous-receipts","labels":labels},"spec":{"accessModes":["ReadWriteOnce"],"resources":{"requests":{"storage":"1Gi"}}}}
    pod={"restartPolicy":"Never","automountServiceAccountToken":False,"securityContext":{"runAsNonRoot":True,"seccompProfile":{"type":"RuntimeDefault"}},
         "containers":[{"name":"receiver","image":IMAGE,"command":["node","/app/run-once.mjs","/receipts","SCHEDULED"],
            "env":[{"name":"GSPC_RECEIPT_MIN_FREE_MIB","value":"64"},{"name":"HOME","value":"/tmp"}],
            "securityContext":{"allowPrivilegeEscalation":False,"readOnlyRootFilesystem":True,"capabilities":{"drop":["ALL"]}},
            "resources":{"requests":{"cpu":"100m","memory":"128Mi"},"limits":{"cpu":"500m","memory":"512Mi"}},
            "volumeMounts":[{"name":"code","mountPath":"/app","readOnly":True},{"name":"receipts","mountPath":"/receipts"},{"name":"tmp","mountPath":"/tmp"}]}],
         "volumes":[{"name":"code","configMap":{"name":name,"items":[{"key":k,"path":v} for k,v in FILES.items()]}},{"name":"receipts","persistentVolumeClaim":{"claimName":"gspc-continuous-receipts"}},{"name":"tmp","emptyDir":{"sizeLimit":"32Mi"}}]}
    cron={"apiVersion":"batch/v1","kind":"CronJob","metadata":{"name":"gspc-continuous-research","labels":labels,"annotations":{"csoai.org/source-bundle-sha256":digest}},
          "spec":{"schedule":"*/15 * * * *","timeZone":"Etc/UTC","suspend":True,"concurrencyPolicy":"Forbid","startingDeadlineSeconds":240,"successfulJobsHistoryLimit":3,"failedJobsHistoryLimit":3,
                  "jobTemplate":{"spec":{"backoffLimit":0,"activeDeadlineSeconds":180,"template":{"metadata":{"labels":labels},"spec":pod}}}}}
    return {"apiVersion":"v1","kind":"List","items":[cm,pvc,cron]}
if __name__=="__main__":print(json.dumps(render(),indent=2))
