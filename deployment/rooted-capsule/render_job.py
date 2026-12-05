"""Render a namespace-scoped, no-network research Job using stock pinned UBI.
Outputs Kubernetes JSON List, accepted by oc apply -f; no cluster write performed.
"""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
BASE="registry.access.redhat.com/ubi9/python-312@sha256:fe8ca882d4a0168b1761ce4baaccd85c800eaffef63f9a130d0d4a74ea26424a"
def render():
    files={"rooted_capsule.py":"tools/rooted_capsule.py","document_lineage_gate.py":"tools/document_lineage_gate.py",
        "receipt.json":"evidence/corrections-attestation-20261201/verified_receipt.json"}
    data={k:(ROOT/v).read_text() for k,v in files.items()}
    suffix=hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()[:12]
    name="gspc-rooted-evidence-"+suffix
    labels={"app":"gspc-rooted-evidence","research":"true"}
    config={"apiVersion":"v1","kind":"ConfigMap","metadata":{"name":name,"labels":labels},"immutable":True,"data":data}
    job={"apiVersion":"batch/v1","kind":"Job","metadata":{"name":name,"labels":labels},
      "spec":{"backoffLimit":0,"activeDeadlineSeconds":120,"ttlSecondsAfterFinished":3600,
      "template":{"metadata":{"labels":labels},"spec":{"restartPolicy":"Never",
        "automountServiceAccountToken":False,
        "securityContext":{"runAsNonRoot":True,"seccompProfile":{"type":"RuntimeDefault"}},
        "containers":[{"name":"verifier","image":BASE,
          "command":["python3","/evidence/rooted_capsule.py","--receipt","/evidence/receipt.json"],
          "env":[{"name":"PYTHONDONTWRITEBYTECODE","value":"1"}],
          "securityContext":{"allowPrivilegeEscalation":False,"readOnlyRootFilesystem":True,"capabilities":{"drop":["ALL"]}},
          "resources":{"requests":{"cpu":"50m","memory":"64Mi"},"limits":{"cpu":"250m","memory":"128Mi"}},
          "volumeMounts":[{"name":"evidence","mountPath":"/evidence","readOnly":True}]}],
        "volumes":[{"name":"evidence","configMap":{"name":name}}]}}}}
    # Only this research workload; no ingress/egress. Enforcement depends on cluster CNI.
    net={"apiVersion":"networking.k8s.io/v1","kind":"NetworkPolicy","metadata":{"name":"gspc-rooted-evidence-deny","labels":labels},
      "spec":{"podSelector":{"matchLabels":labels},"policyTypes":["Ingress","Egress"]}}
    return {"apiVersion":"v1","kind":"List","items":[config,net,job]}
if __name__=="__main__": print(json.dumps(render(),indent=2))
