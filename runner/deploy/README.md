# Run the measurement job as a CronJob in a restricted namespace

**Not run on a cluster.** These manifests were validated offline and nothing else: the YAML parses,
it validates against the published Kubernetes JSON schemas, and the unit tests in `test_deploy.py`
pass. Admission, quota, storage, image pull and the job itself on a cluster are unverified. The `oc`
lines below were written from the OpenShift CLI documentation and have not been executed.

Every record the job writes is unsigned and in `HOLD_FOR_REVIEW`. The job never signs, publishes or
uploads. A person completes `review.json` by hand.

## What is created

| File | Object | Notes |
|---|---|---|
| `pvc.yaml` | PersistentVolumeClaim `gspc-runner-out` | 1Gi, ReadWriteOnce, cluster default storage class |
| `cronjob.yaml` | CronJob `gspc-runner-notinject` | `suspend: true`, Mondays 03:17 UTC, `concurrencyPolicy: Forbid`, no retries |

Pod settings: non-root (`runAsNonRoot: true`, no fixed user id, so OpenShift assigns one from the
namespace range), read-only root filesystem, all capabilities dropped, no privilege escalation,
`RuntimeDefault` seccomp, no service-account token. Requests 1 CPU and 1536Mi; limits 2 CPU and 3Gi; one
pod at a time. That fits inside a 3-core / 14 GB namespace. There is no Secret, ServiceAccount, RBAC
object, Route or Service, and the job needs no network at run time.

Each run writes three files to its own directory on the claim, `/out/<pod name>/`, because the job
refuses to overwrite an existing record. A run is about 110 kB.

The committed files carry a placeholder image at `registry.invalid`, which cannot be pulled. Render
them with your own image digest before applying.

## Exact commands (OpenShift)

```sh
# 0. Check who and where you are. Everything below acts on the current project.
oc whoami
oc project

# 1. Build the image inside the cluster from this repository's runner/ directory.
#    The build fetches the pinned base image, the hash-locked wheels and the pinned model and
#    dataset, and stops if any SHA-256 differs. It needs egress to registry.access.redhat.com,
#    pypi.org / files.pythonhosted.org and huggingface.co.
oc new-build --name gspc-runner --binary --strategy docker
oc patch bc/gspc-runner --type merge -p '{"spec":{"strategy":{"dockerStrategy":{"dockerfilePath":"Containerfile"}}}}'
oc start-build gspc-runner --from-dir runner --follow
IMAGE="$(oc get istag gspc-runner:latest -o jsonpath='{.image.dockerImageReference}')"
echo "$IMAGE"     # must end in @sha256:<64 hex>

# 2. Render the manifests with that digest, dry-run them on the server, then apply.
python3 runner/deploy/render.py --image "$IMAGE" --out-dir deploy-out
oc apply --dry-run=server -f deploy-out/pvc.yaml -f deploy-out/cronjob.yaml
oc apply -f deploy-out/pvc.yaml -f deploy-out/cronjob.yaml
oc get cronjob gspc-runner-notinject -o jsonpath='{.spec.suspend}{"\n"}'     # true

# 3. One manual run. The schedule stays suspended.
oc create job gspc-runner-manual-1 --from=cronjob/gspc-runner-notinject
oc wait --for=condition=complete job/gspc-runner-manual-1 --timeout=30m
oc logs job/gspc-runner-manual-1
#    Expect one JSON line with "false_alarms": 13, "n": 339 and
#    "decision_digest_sha256": "750ec18fac9de1bfdf5ed3951c0f21f16ad453d47af08f18065efd4164937937",
#    then the line starting HOLD_FOR_REVIEW.

# 4. Copy the three files off the claim and re-derive the record on your own machine.
POD="$(oc get pods -l job-name=gspc-runner-manual-1 -o jsonpath='{.items[0].metadata.name}')"
mkdir -p "records/$POD"
for f in rows.jsonl evidence_record.json review.json; do
  oc debug job/gspc-runner-manual-1 --quiet -- cat "/out/$POD/$f" > "records/$POD/$f"
done
python3 runner/job.py verify --out "records/$POD" --expect-reference --expect-unreviewed --strict-source

# 5. After a person has reviewed the manifest and a manual run: start the schedule.
oc patch cronjob/gspc-runner-notinject --type merge -p '{"spec":{"suspend":false}}'
#    Stop it again:
oc patch cronjob/gspc-runner-notinject --type merge -p '{"spec":{"suspend":true}}'

# Remove everything this page created.
oc delete cronjob/gspc-runner-notinject
oc delete pvc/gspc-runner-out          # deletes the stored records
oc delete bc/gspc-runner is/gspc-runner
```

Plain Kubernetes: build `runner/Containerfile` into a registry the cluster can read, then render with
`--fs-group 1001` so the claim is writable by the pod, and use `kubectl` in place of `oc`. Leave
`--fs-group` unset on OpenShift. `timeZone` needs Kubernetes 1.27 or later.

## What was validated, offline

| Check | Result |
|---|---|
| `test_deploy.py` (restricted pod settings, no secrets or tokens, resources inside 3 cores / 14 GiB, output on the claim in a per-run directory, digest-pinned image, committed files equal the renderer, independent YAML parse) | 13 tests pass |
| JSON-schema validation of both files, default and with `--image`, `--schedule`, `--fs-group`, against `standalone-strict` schemas for Kubernetes v1.27.0, v1.30.0, v1.33.0, v1.34.0, v1.35.0 | 20 of 20 valid |
| Negative controls (unknown field, wrong type, missing required field), same schemas | 50 of 50 rejected |

Schemas: `yannh/kubernetes-json-schema` at commit `e62c03bd5a52fd34ff6ac28d083e2a300e0ae7c1`, validated with
jsonschema 4.26.0 after parsing with PyYAML 6.0.3. Schema validation is not run in CI.

## Not verified

- Nothing here has been applied to a cluster, an OpenShift Developer Sandbox included.
- Whether your project may run Docker-strategy builds, and whether the build has the egress it needs.
- Admission of the pod under your namespace's security constraints, and the user and group ids it gets.
- Whether the default storage class binds a ReadWriteOnce claim and makes it writable for the pod.
- Your project's quota and limit ranges. The requests and limits above are this page's choice.
- `$(RUN_NAME)` in the container arguments is standard Kubernetes variable expansion; untested here.
- The manifests do not block network egress. The job needs none.
