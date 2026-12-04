# Scheduled fact-axis producers on Red Hat OpenShift (unsigned candidates, research only)

This runs the existing producers of the 8 financial GSPC axes and of effect-binding inside a Red Hat OpenShift namespace, on a schedule. The producers come from `CSOAI-ORG/councilof-ai` unchanged. `producers.lock.json` pins them to one commit and to the SHA-256 of every file. Their outputs are **unsigned candidates**: they stay on the namespace volume, they are not board rows, and nothing here signs, uploads or publishes.

`render.py` produces:
- an immutable ConfigMap with the runner, the lock and the pinned files;
- one 2 GiB PVC, `gspc-facts-data`, for run outputs and receipts;
- two CronJobs, both suspended until the namespace owner enables them.

There is no Route, Service, RBAC, Secret, service-account token, cluster-level object or listener. The image is `registry.access.redhat.com/ubi9/python-312`, pinned by its linux/amd64 digest. The producers use only the Python standard library, so nothing is pip-installed. Each pod requests 200m CPU and 512Mi.

| CronJob | Schedule (UTC) | Wrapped command (fixed) | Axes |
|---|---|---|---|
| `gspc-facts-financial` | `40 5 * * *` (daily 05:40) | `scripts/grade_financial_ledgers.py --gspc-facts --facts-only` | provenance-controls, reserve-attestation, regulatory-framework, distribution-integrity, custody-disclosure, ai-adoption-components, labour-components, humanoid-labour-index |
| `gspc-facts-effect-binding` | `20 6 2 * *` (2nd of the month, 06:20) | `scripts/effect-binding/probe_listed.py --out <tree>/out/effect-binding` | effect-binding |

`--facts-only` is needed. Without it, `grade_financial_ledgers.py` first runs the facts rubric (`gspc_financial_facts.py`), then a second stage (bank and SWIFT n cards, not a GSPC axis). That second stage's argparse rejects `--gspc-facts` and exits 2.

## Each run (`run_facts.py`)

1. Checks the whole receipt chain. A receipt that does not hash to itself, a broken predecessor link, or a changed newest `run.json` stops the run.
2. Checks every pinned file against the lock (`SOURCE_DIGEST_MISMATCH` stops the run). Copies the files into a scratch tree under `/tmp`.
3. Reads the board's `daily_report_quotation.held_axes` from `https://councilof.ai/api/gspc` and adds it to the static list (policy_as_of 2026-11-22). No output of a held axis is kept. If every axis of a producer is held, the producer is not run.
4. Runs the producer in the scratch tree, with its fixed arguments only, so every path it writes lands in that tree and never in a checkout.
5. Copies what the producer wrote to `runs/<run_id>/outputs/<path the producer used>`.
   - Files are opened with `xb` and made read-only, so they are written once. The pod sets `fsGroupChangePolicy: OnRootMismatch`, so the kubelet does not make them group-writable again on the next mount.
   - Byte-identical files are hard-linked. The financial producer writes each artifact twice, under `public/interop/` and `dist/client/interop/`.
6. Writes `runs/<run_id>/run.json` once. It records:
   - the command, the exit code and the state;
   - the councilof-ai commit and every pinned file's SHA-256;
   - the runner, lock and image digests;
   - the holds, and the outputs with their SHA-256;
   - per-axis counts and states;
   - `signature: NOT_ISSUED` and `publication: NOT_PUBLISHED`.
7. Under a file lock, checks the chain again and appends a receipt to `runs/receipts.jsonl`. The receipt carries:
   - the run file's SHA-256 and the previous receipt's SHA-256;
   - the same commit and file digests;
   - the per-axis status and n.

States: `COMPLETED`, `PRODUCER_FAILED`, `PRODUCER_TIMEOUT`, `NO_OUTPUT`, `HELD_NOT_RUN`. Every state gets a receipt. Only `COMPLETED` and `HELD_NOT_RUN` exit 0.

`python3 run_facts.py --verify` re-checks the volume read-only. It checks the chain, then every `run.json` and every stored output against its recorded SHA-256.

## Limits

- **Regulatory annotation.** The financial producer attaches `regulatory_at_measurement` to every artifact. A fresh official-source acquisition needs `scripts/mechanism/capture_frozen_live.py`, which reads `public/interop/corpus-v3/manifest.json` (838 KB). That does not fit in one ConfigMap with everything else, so it is not vendored (see `not_vendored` in the lock). The producer then records `source_acquisition.mode: OFFICIAL_ACQUISITION_UNAVAILABLE` and screens the frozen report pinned in the lock. The axis facts themselves are fetched live on every run.
- **Size.** That annotation embeds the 249 KB frozen report in each artifact. One financial run stores about 3 MB after hard-linking, so the 2 GiB volume holds roughly 600 daily runs.
- **Effect-binding scope.** `probe_listed.py` probes only the hand-named list: 1 entry at the pinned commit. It sends initialize and tools/list, and never a tools/call. By its own design every row stays `UNMEASURED` on effect binding. The board row (n 261, 2026-09-22) rests on the 600-server frozen-slice re-probe (`eb-monthly-pod.sh`), which is not wrapped here.
- **humanoid-labour-index.** The pinned producer carries the C-2026-0917-03 fix for the sanctuary.ai false PASS. Every PASS carries its quote.
- **Scope.** No signing, no publication, no release authority, and no human approval is claimed. Do not quote these candidates as board figures.

## Deploy, after `oc login`

The ConfigMap is about 440 KB. Client-side `oc apply` would copy it into the 256 KB `last-applied-configuration` annotation, so apply server-side.

```
python3 render.py > /tmp/gspc-facts.json         # or: --src DIR holding the pinned files
oc apply --server-side --dry-run=server -f /tmp/gspc-facts.json
oc apply --server-side -f /tmp/gspc-facts.json
oc create job gspc-facts-financial-manual-1 --from=cronjob/gspc-facts-financial
oc create job gspc-facts-effect-binding-manual-1 --from=cronjob/gspc-facts-effect-binding
oc logs job/gspc-facts-financial-manual-1; oc logs job/gspc-facts-effect-binding-manual-1
oc patch cronjob gspc-facts-financial --type merge -p '{"spec":{"suspend":false}}'
oc patch cronjob gspc-facts-effect-binding --type merge -p '{"spec":{"suspend":false}}'
```

Re-applying the rendered manifest suspends both CronJobs again.

To move the pin:
1. Fetch the listed paths at the new commit.
2. Update `commit` and every SHA-256 in `producers.lock.json`.
3. Re-render. The ConfigMap name and `csoai.org/source-bundle-sha256` change with the bundle.

Tests: `python3 -m unittest -v test_openshift_facts`. They cover:
- the receipt chain: linking, a tampered or dropped receipt, a changed predecessor run file;
- the wrapper's fixed argument handling;
- a fake producer run: outputs land on the volume write-once, a held axis is not kept, a changed source byte is refused, and `--verify` catches an edited output;
- a manifest that is namespace-only, digest-pinned, suspended and small;
- a lock that covers exactly the 9 unheld axes.
