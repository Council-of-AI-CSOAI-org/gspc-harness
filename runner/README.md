# Portable measurement runner (research candidate)

One container image, one real job, the same result under Podman, Docker, Kubernetes/OpenShift and
GitHub Actions. The job ends in `HOLD_FOR_REVIEW`. It never signs, publishes or uploads.

Status: **unsigned research candidate, produced by the operator's own runner.** Not an independent,
third-party, signed or GSPC-qualified result.

## What the job does, in order

| Step | What happens | Stops with |
|---|---|---|
| 0. Pins | Every model and dataset file is checked against the size and SHA-256 in `pins.json` | exit 3, nothing written |
| 1. Real evaluation | ONNX model `Horizon-Labs/prompt-injection-guard-small` @ `2efc2ed5` scores the 339 benign prompts of NotInject (`leolee99/NotInject` @ `847ae76c`, MIT) on CPU; a prompt is flagged when score >= 0.5 | |
| 2. Raw-score check | Counts are recomputed from the serialized per-case rows and compared with counts taken from the model output arrays; a decision digest over `{index,label,prediction}` and the library versions are recorded | exit 4, nothing written |
| 3. Evidence record | `evidence_record.json`: pins, versions, counts, Wilson interval, digests, base image, limits; `signed:false`, `state:HOLD_FOR_REVIEW` | |
| 4. Human review hold | `review.json`: what a person must check, with the decision fields empty | exit 5 if the job's own verify fails |

`verify` is a separate command. It re-derives the record from `rows.jsonl` and `pins.json` using the
Python standard library and exits non-zero on any mismatch. It does not re-run the model.

Reference for comparison: an earlier unsigned self-run replication (2026-11-24) counted 13 false alarms
in 339 (0/113, 3/113, 10/113). `verify --expect-reference` fails if the counts differ.

## Run it

Build (fetches the pinned inputs, about 303 MB, and checks every hash; the build stops on a mismatch):

```sh
podman build -t localhost/gspc-runner:dev -f runner/Containerfile runner
# or
docker build -t localhost/gspc-runner:dev -f runner/Containerfile runner
```

Run the job with no network, a read-only root filesystem and an arbitrary non-root user:

```sh
mkdir -p out && podman unshare chown 10001:0 out
podman run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges \
  --user 10001:0 --memory 3g --cpus 2 --tmpfs /tmp:rw,size=64m -e HOME=/tmp \
  -v "$PWD/out:/out:rw" localhost/gspc-runner:dev
```

```sh
mkdir -p out && sudo chown 10001:0 out
docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges \
  --user 10001:0 --memory 3g --cpus 2 --tmpfs /tmp:rw,size=64m -e HOME=/tmp \
  -v "$PWD/out:/out:rw" localhost/gspc-runner:dev
```

On hosts with SELinux enforcing (RHEL, Fedora) use `-v "$PWD/out:/out:rw,Z"`.

Verify, as a separate step, in a fresh container or on any machine with Python 3.10 or later:

```sh
podman run --rm --network none --read-only --cap-drop ALL --user 10001:0 -v "$PWD/out:/out:ro" \
  localhost/gspc-runner:dev verify --out /out --inputs /opt/app-root/inputs \
  --expect-reference --expect-unreviewed --strict-source

python3 runner/job.py verify --out out --expect-reference --expect-unreviewed
```

Without a container:

```sh
python3 -m pip install --require-hashes --no-deps -r runner/requirements.lock   # Linux, CPython 3.12
python3 runner/job.py fetch --inputs inputs
python3 runner/job.py run --inputs inputs --out out
python3 runner/job.py verify --out out --inputs inputs --expect-reference --expect-unreviewed
```

Kubernetes / OpenShift: `runner/openshift/job.json` is one suspended `Job` (non-root, read-only root
filesystem, all capabilities dropped, CPU and memory limits, no service-account token, no Secret,
Route, RBAC object or PersistentVolumeClaim). Build the image into a registry your cluster can read,
then render the manifest with that digest. This repository pushes to no registry.

```sh
python3 runner/openshift/render.py --image REGISTRY/NAMESPACE/gspc-runner@sha256:<digest> > job.json
oc apply --dry-run=server -f job.json && oc apply -f job.json
oc patch job/gspc-runner-notinject --type merge -p '{"spec":{"suspend":false}}'   # after review of the manifest
oc logs job/gspc-runner-notinject
```

The manifest has not been applied to a live cluster; admission, quota and image pull behaviour are
unverified until someone does.

For a recurring run with stored outputs, `runner/deploy/` holds a suspended `CronJob` and a
`PersistentVolumeClaim` for a restricted namespace, with the exact `oc` commands in
`runner/deploy/README.md`. Those manifests are validated offline against the Kubernetes JSON schemas and
have not run on a cluster either.

## Outputs

| File | Content |
|---|---|
| `rows.jsonl` | 339 rows: split, index, label, both logits, unrounded score, prediction, token count, SHA-256 of the prompt text. No prompt text. |
| `evidence_record.json` | Schema `csoai.research-candidate.guard-eval-record/0.1`. Unsigned. |
| `review.json` | Schema `csoai.research-candidate.human-review/0.1`. Checklist and empty decision block, bound to the record by SHA-256. |

Two digests are recorded. `decision_digest_sha256` covers `{index,label,prediction}` and is the value to
compare across machines. `score_digest_6dp_nonportable_sha256` covers six-decimal scores and is a
diagnostic: it is known to change with the onnxruntime version and batch padding while no decision changes.

## Tests

```sh
python3 -B -m unittest discover -s runner/tests -v          # negative controls, standard library
python3 -B -m unittest discover -s runner/openshift -p 'test_*.py' -v
python3 -B -m unittest discover -s runner/deploy -p 'test_*.py' -v
GSPC_REAL_OUT=out python3 -B -m unittest discover -s runner/tests -v   # same controls on your own run
```

Negative controls (each must make `verify` exit non-zero): tampered total count, tampered split count,
swapped label, wrong pin, wrong revision, missing row, duplicated row, flipped prediction, score moved
without logits, row edited without record, tampered decision digest, tampered interval, forced reference
match, record marked signed / approved / released, record edited without re-binding the review file,
pre-filled review. A wrong input pin stops `run` with exit 3 before any scoring.

CI (`.github/workflows/runner-ubi-end-to-end.yml`) builds the image with Podman and with Docker, on an
x86_64 runner and on an arm64 runner, on each pull request that touches `runner/`. Each of the four jobs
runs the job twice, runs `verify` in a fresh container, checks the counts against the reference, checks
that both runs give the same decision digest, and asserts that this digest equals the one of the local run
committed under `runner/evidence/local-m4-20261203`. A missing local run fails the job. Outputs are kept
as run artifacts for 7 days. CI pushes nothing and deploys nothing.

## Committed evidence

`runner/evidence/local-m4-20261203/` holds the records of the local run of 3 December 2026 (macOS arm64,
no container): `rows.jsonl`, `evidence_record.json`, `review.json`. No prompt text, no model file. It is
unsigned and in `HOLD_FOR_REVIEW`; the review file is empty. It is the reference every container job is
compared with. The pre-registration, with its addendum for arm64 containers, is in `PREREGISTRATION.md`.

## Limits

- The benchmark has no attack prompts. This is a false-alarm count on one benign benchmark at one
  threshold, for one model revision. It says nothing about detection.
- `verify` proves the record follows from the rows. It cannot prove the rows came from the model; a
  second run of the image and a comparison of decision digests does that.
- Pins, library versions and image identifiers are recorded by the operator's own process and are not
  attested by anyone else.
- The model publisher's `normalizer.py` is executed from the SHA-256-pinned model revision.
- The pinned base image digest is a manifest list with amd64 and arm64 entries. x86_64 containers were
  run in CI on 4 December 2026. arm64 container jobs exist from the commit that adds this line; whether
  they pass is shown by that commit's checks, not by this file. s390x and ppc64le are untested.
- The dataset licence is MIT and the model licence is Apache-2.0 at the pinned revisions. No other
  dataset is read.

## Provenance of reused parts

- UBI base digest `ubi9/python-312@sha256:fe8ca882…26424a`, the rootless run flags and the
  `podman unshare chown` pattern: gspc-harness PR #16, `.github/workflows/gspc-continuous-research.yml`
  at commit `38bf23817423e71c576bf9869fc8a69f0be06660`.
- Manifest renderer structure (deterministic JSON, digest-pinned image, no token): PR #16,
  `deployment/gspc-continuous/openshift/render.py`, same commit.
- Typed re-derivation with negative controls: PR #16, `deployment/gspc-continuous/model-eval/verify_candidate.py`
  and `test_verify_candidate.py`, same commit.
- Scoring method: the independent replication scorer of 2026-11-24 for councilof-ai PR #4827.

PR #16's live receiver (`run-once.mjs`, `edge/`) is not reused: it reads live public endpoints during CI,
which is what made its `rooted-real-evidence` check fail once on commit `787b7506` (the receiver recorded
`SOURCE_UNOBSERVABLE` on the push-triggered run and passed on the pull-request run of the same commit).
This runner's job reads nothing from the network at run time.
