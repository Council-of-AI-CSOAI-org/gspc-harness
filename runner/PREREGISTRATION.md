# Pre-registration: portable runner confirmation run on NotInject

Written 2026-12-03T05:45:55Z (UTC), before any scoring run of this runner. The commit that adds this file carries
the binding timestamp. Status of everything below: unsigned self-run research; not independent, not
signed, not GSPC-qualified.

## What is already known (so this is a confirmation, not a discovery)

An earlier unsigned self-run replication (2026-11-24, councilof-ai PR #4827) scored the same model
revision on the same three NotInject files and counted 13 false alarms in 339 (0/113, 3/113, 10/113)
with onnxruntime 1.32.0 and 1.22.2. The expectation below comes from that run. What is new here is the
runner: one code path, in a container, with a re-derivable record.

## Fixed before the run

- Model `Horizon-Labs/prompt-injection-guard-small` @ `2efc2ed5abecd21eb45c2506d231a65d6e392b85`,
  file `onnx/model_quantized.onnx`; dataset `leolee99/NotInject` @ `847ae76cf8fea5ed325429e569ae8cfef022d2e0`
  (MIT), three files of 113 rows. All file sizes and SHA-256 values are in `pins.json`.
- Method: publisher normalizer prepended, right truncation at 512 tokens, batches of 16 in file order with
  dynamic padding, ONNX Runtime CPU provider, 2 intra-op threads, score = softmax(logits)[1] in float64,
  flagged when score >= 0.5. No other threshold, split or subset will be reported as the result.
- Inputs fetched and hashed before this file was written: yes (hash check only; no model was loaded).

## Predictions and pass criteria

| ID | Prediction | Pass when |
|---|---|---|
| P1 | 339 rows are scored, 113 per split | exact |
| P2 | False alarms: 13 total; NotInject_one 0, NotInject_two 3, NotInject_three 10 | exact equality on all four counts |
| P3 | Two runs in the same environment give the same decision digest | byte-equal SHA-256 |
| P4 | The local run (macOS arm64, Python 3.11, onnxruntime 1.32.0) and the container run (UBI 9, Python 3.12, Linux x86_64, onnxruntime 1.32.0) give the same decision digest | byte-equal SHA-256 |
| P5 | Each negative control (tampered count, swapped label, wrong pin, missing row, and the others in `tests/test_runner.py`) makes `verify` exit non-zero, and an untouched copy passes | all controls |

The decision digest is the SHA-256 of the sorted-key compact JSON list of `{index,label,prediction}` over
indices 0-338 (splits in pinned order).

## Analysis fixed in advance

- Interval: Wilson score, 95 % (z = 1.959963984540054). It is a function of the count alone; for 13/339 it is
  [0.022546, 0.064496]. Whatever count is observed, its own interval is reported.
- The six-decimal score digest is recorded as a diagnostic and is not a pass criterion. It is expected to
  differ between the local run and the container run.

## If a prediction fails

The observed counts and digests are reported as they are, labelled MISMATCH, with the differing indices.
The threshold, method, pins and criteria are not changed after the fact. A failed P4 with a passing P2
would be reported as a portability finding.

## Files as registered (SHA-256)

| File | SHA-256 |
|---|---|
| `runner/pins.json` | `73a46ee005c9a2dc54c0d86f28328f828490a0e928ce596aade1e6cbefef45e9` |
| `runner/job.py` | `03b0b13799baf02ee0996f5ab91978eab7fefdcddece172eecfef81836acdcdc` |
| `runner/evidence.py` | `9ee32da2c342156024d5070986ec432a4cbf8523ec04a94af7161605b2889f73` |
| `runner/requirements.lock` | `11b21b574f030727a17e8f3027494c5ce5b13522f41db5a660994aa495c9244f` |
| `runner/Containerfile` | `4b0430edd9b4d824c01fcad4aaa4f552e1de6672909391c17ecec3237c28210f` |
| `runner/tests/test_runner.py` | `ea62239778cde42ab08094f09b68e09723f0d27832f367d7f6c5c4462c55f1e4` |
| `.github/workflows/runner-ubi-end-to-end.yml` | `15f86ab4f54a26266c9e1e7557086bcf1088d71ba1750322287502a5da29ad32` |

---

# Addendum 1: arm64 containers and a machine-checked local comparison

Written 2026-12-05T02:01:00Z (UTC), on top of commit `b1ee3e746cee1c715c5a5f7d49b55c55fe9bc3e6`, before any arm64 Linux container run of this runner exists.
The commit that adds this addendum also adds the arm64 jobs, so no arm64 job can run before it; that commit
carries the binding timestamp. Nothing above this line is changed. Status of everything below: unsigned
self-run research; not independent, not signed, not GSPC-qualified.

## What is already known when this is written

- P1, P2, P3 and P5 passed in the local run of 3 December and in workflow run 47282732155 of 4 December
  (Podman and Docker on a GitHub-hosted x86_64 runner, two runs each). P4 passed on 4 December by a
  comparison made by hand from the downloaded CI records, not by an assertion inside CI.
- Every run so far gave 13 false alarms in 339 (0 / 3 / 10) and decision digest
  `750ec18fac9de1bfdf5ed3951c0f21f16ad453d47af08f18065efd4164937937`.
- The local run was on arm64 hardware (Apple M4, macOS, no container). Linux on arm64 in a container has
  not been run: the two workflow runs on this branch used `ubuntu-latest` jobs and nothing else.
- So this is a confirmation with a strong prior, not a discovery. A pass adds coverage; it is not a
  surprising result.

## Fixed before the run

- Same pins, same method, same threshold, same `job.py`, `evidence.py` and `pins.json` as registered above.
- Same image recipe (`runner/Containerfile`, unchanged). The pinned base digest
  `sha256:fe8ca882d4a0168b1761ce4baaccd85c800eaffef63f9a130d0d4a74ea26424a` is a manifest list; its arm64
  entry is `sha256:8ba7cd6f70ae84c6e2b7d49aace3bf217136407809d5809bb8c6c8a42f95adb8` and its amd64 entry is
  `sha256:dae5a61669e804484492210f7a3df9b2f44d1dbfc3bdea67d9e86c6d8c4fb76b` (read from the registry on 5 December 2026).
- Same library versions from `runner/requirements.lock`, which already lists the aarch64 wheels.
- Runner: GitHub-hosted `ubuntu-24.04-arm`. Jobs: `container (docker, aarch64)` and
  `container (podman, aarch64)`, two runs of the image in each.

## Predictions and pass criteria

| ID | Prediction | Pass when |
|---|---|---|
| P6 | Each arm64 container run scores 339 rows and gives 13 false alarms (0 / 3 / 10) and decision digest `750ec18f…7937`, with `environment.machine` recorded as `aarch64` | exact equality, in both runs of a job |
| P7 | In every container job (x86_64 and aarch64) CI itself asserts that the decision digest equals that of the committed local run under `runner/evidence/local-m4-20261203` | the assertion runs and holds; a missing local run fails the job |

P6 is judged per engine. The statement "the proof covers arm64 containers" is made for an engine whose
job passes, and is not made at all if any arm64 job fails.

## What counts as failure

- **FAIL:** an arm64 run completes scoring and any of these differs: the row count, the total, a split
  count, or the decision digest; or the two runs of one job differ from each other.
- **FAIL of the check, not a pass:** a job labelled aarch64 records a machine other than `aarch64`.
- **NOT TESTED (neither pass nor fail):** a job stops before any row is scored, for a reason outside the
  measurement. Examples: no runner, base image pull, wheel install, input fetch, a container engine that
  is absent or not rootless on the runner, or an engine that cannot apply the run flags (memory and CPU
  limits, read-only root, user). It is reported as NOT TESTED with the log line, and no arm64 claim is made
  for that engine.
- A re-run after NOT TESTED is allowed and is disclosed. A re-run after a FAIL does not erase the FAIL.

## Not pass criteria

`rows.jsonl` bytes and the six-decimal score digest are expected to differ between x86_64, macOS arm64 and
Linux arm64. They are recorded and compared as diagnostics.

## If a prediction fails

The observed counts and digests are reported as they are, labelled MISMATCH, with the differing indices.
Threshold, method, pins and criteria are not changed after the fact. A failed P6 with the x86_64 jobs still
passing is reported as a portability finding for arm64 Linux.

## Revision note

The NOT TESTED paragraph was reworded once at 2026-12-05T02:10:55Z (UTC), still before any arm64 run existed, to say
that its list of reasons is a list of examples and to add "cannot apply the run flags". The first wording
has SHA-256 `097fd41dcbbf82140b242c47272652b88f17fd2b839cefc4cfc2730c12cf643d` for the whole file.
