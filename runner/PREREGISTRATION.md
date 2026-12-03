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
