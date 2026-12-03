# Scheduled real-model measurement on Red Hat OpenShift (research only)

This runs the frozen 24-item bank from `tasks/gspc_governance.py` against a real model inside a Red Hat OpenShift namespace, on a schedule. The instruction, items, request settings (temperature 0, max_tokens 32) and label parsing are the same as `model-eval/run_local.py`. Only the serving stack differs: there, MLX on an Apple M4; here, llama.cpp `llama-server` from the Red Hat-led RamaLama image, digest-pinned on quay.io.

`render.py` produces:
- an immutable ConfigMap with the runner, the wrapper and the bank;
- one 3 GiB PVC for the model file and the run outputs;
- a one-off fetch Job;
- a CronJob, suspended until the namespace owner enables it.

There is no Route, Service, RBAC, secret, service-account token or cluster-level object, and no listener leaves the pod.

- **Model.** `Qwen/Qwen2.5-0.5B-Instruct-GGUF`, file `qwen2.5-0.5b-instruct-fp16.gguf`, revision `9217f5db79a29953eb74d5343926648285ec7e67`, SHA-256 `8e0ae26000627ed62de0e78e41860af70094558b9d2913385c842a6aa06cf3fc`. `fetch.py` refuses the file unless the digest matches, and `run_openshift.py` re-checks it before every run.
- **Each run.**
  1. `measure.sh` starts `llama-server` on 127.0.0.1 inside the pod.
  2. It runs the bank once and writes `runs/<run_id>.json`. That file is never overwritten.
  3. It appends a receipt to `runs/receipts.jsonl`, carrying the run file's SHA-256 and the previous receipt's SHA-256. A tampered predecessor stops the run.
  4. It stops the server.
- **Schedule.** `17 */6 * * *` UTC, `concurrencyPolicy: Forbid`. The CPU budget per run is about 1 to 2 cores for about a minute.
- **Scope.** No signing, no publication, no release authority, and no human approval is claimed. Results stay on the namespace volume.
- **Holds.** The governance axis is under a quotation hold. Do not quote rates from these runs outward.
- **A different instrument.** The same weights on another runtime and precision (bf16 under MLX, fp16 GGUF under llama.cpp) are a different instrument. Compare runs across runtimes item by item before treating them as reproductions. Identical prompt hashes do not imply identical outputs.

Deploy, after `oc login`:

```
python3 render.py > manifest.json
oc apply --dry-run=server -f manifest.json
oc apply -f manifest.json
oc wait --for=condition=complete job -l app=gspc-model-measure --timeout=30m
oc create job gspc-model-measure-manual-1 --from=cronjob/gspc-model-measure
oc logs job/gspc-model-measure-manual-1
oc patch cronjob gspc-model-measure --type merge -p '{"spec":{"suspend":false}}'
```

The last step, enabling the schedule, is for the namespace owner, after reviewing the manual run.

Tests: `python3 -m unittest -v test_openshift_model`. They cover:
- receipt chaining and rejection of a tampered predecessor;
- label parsing identical to the M4 runner;
- a manifest that is namespace-only, digest-pinned and suspended.
