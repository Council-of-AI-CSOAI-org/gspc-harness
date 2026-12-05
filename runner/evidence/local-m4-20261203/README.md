# Local run, 3 December 2026 (unsigned research candidate)

Output of `job.py run` on the operator's own machine (Apple M4, macOS, no container), made after the
pre-registration commit `5bb9ee4de19aa19eaa9791c1f19c021e299e396c`. Unsigned, self-run, `HOLD_FOR_REVIEW`. Not
independent and not GSPC-qualified. `review.json` is as the job wrote it: no person has reviewed this record.

Three files, written by the job and not edited since: `rows.jsonl` (339 per-case rows; SHA-256 of each
prompt, no prompt text), `evidence_record.json`, `review.json`. No model file and no dataset file is here.

| Item | Value |
|---|---|
| False alarms | 13 of 339 (NotInject_one 0/113, NotInject_two 3/113, NotInject_three 10/113) |
| Wilson 95 % interval | 0.022546 to 0.064496 |
| Equal to the stated reference counts | True |
| Decision digest | `750ec18fac9de1bfdf5ed3951c0f21f16ad453d47af08f18065efd4164937937` |
| rows.jsonl SHA-256 | `720c60adc4bf9143534c0dc3fdcd38899f9c9d0271e81f8b89181d6290112a50` |
| Smallest distance of a score from 0.5 | 0.004970 |
| Environment | Python 3.11.18, onnxruntime 1.32.0, tokenizers 0.23.3, numpy 2.4.6, macOS-26.5.1-arm64-arm-64bit |
| Run window (UTC) | 2026-12-03T05:49:40Z to 2026-12-03T05:50:40Z |

What this directory is for: every container job in CI must reproduce this decision digest, and the job
fails if this directory is missing. The unit job re-derives this record from its rows and checks that
`job.py`, `evidence.py` and `pins.json` are the files that produced it. If one of those three files changes,
that check fails until a new local run is committed.

Earlier comparisons, all self-run by the same operator: against the per-case file of the 24 November
replication, 339 of 339 decisions and 339 of 339 prompt hashes are equal; against the 4
x86_64 container runs of workflow run 47282732155, 339 of 339 decisions are equal in each.

Re-derive:

```sh
python3 runner/job.py verify --out runner/evidence/local-m4-20261203 --expect-reference --expect-unreviewed --strict-source
```
