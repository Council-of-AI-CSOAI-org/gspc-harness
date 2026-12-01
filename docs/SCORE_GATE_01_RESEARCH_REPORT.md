# SCORE-GATE-01: When an AI benchmark silently converts missing answers into errors

**Council of AI / GSPC technical research report — 1 December 2026**
**Status: EXECUTED, reproducible software defect and correction. Not an AI model capability evaluation, cloud penetration test, signed Council measurement capsule, production x402 payment, third-party peer review or regulatory certification.**

## Abstract

We attempted a real execution of Council's published GSPC EU AI Act governance evaluation on an installed Inspect AI 0.3.204 runtime and encountered an immediate API incompatibility: the scorer's four metric declarations used `@metric(scores="unreduced")`, an argument the current metric decorator does not accept. A minimal compatibility repair exposed a second, more consequential evidence defect. On a 24-item mock-model run, the source scorer recorded **24 NOANSWER results** because the mock returned no legal risk-tier token; however, the metric reducer supplied numeric zeros to the custom metrics and the public-facing evaluation aggregate reported **usable_n=24; unmeasured=0; accuracy=0**. This is a denominator-integrity failure: observed nonanswers were transformed into reported wrong answers. We implemented an explicit missingness marker preserved across the reducer, a source-score integrity gate that reopens full Inspect logs and independently reconciles each aggregate, and regression tests. The corrected run reports **usable_n=0; unmeasured=24; accuracy=NaN (withheld)**. The detector refuses the earlier completed evaluation (HOLD_MISMATCH), accepts the repaired record's source-level metric parity, and grants **no signing, public quotation, payment or human-execution authority** in either case.

This is an *actual software experiment* with saved evaluator logs and source digests. It does not establish real model safety, guardrail efficacy, or exploitation of a production system.

## Why it matters

A measurement capsule provides cryptographic integrity for a claim and method; integrity alone cannot rescue an incorrect numerator/denominator. If a report with a hidden denominator defect is signed and then distributed or charged for via x402, recipients can verify that the report's bytes are unchanged while remaining misinformed about the underlying measurement. The correct architecture requires a **score-integrity preflight** before capsule issuance and before any paid evidence delivery, while maintaining a separate human approval for consequential decisions.

This addresses the exact kind of documentation-to-assurance gap discussed in Red Hat Research's 2026 paper *Documentation is not assurance: five tests for AI governance that works*: make claims specifiable, evidenceable, accountable, verifiable and maintainable. It is also relevant to Red Hat Developer's 12 November 2026 *Agent harness engineering: separating model capabilities from enforcement*: model outputs, scoring infrastructure, tool execution and accountability must have different trust boundaries. Neither Red Hat source constitutes endorsement of this Council experiment.

## Study question, baselines and provenance

**RQ1:** Does the current pinned GSPC runtime run the declared tasks as published? **No before compatibility correction.** Initial attempt failed at import: `TypeError: metric() got an unexpected keyword argument 'scores'` in `tasks/_gspc_scoring.py` before sample evaluation.

**RQ2:** Given the same deterministic mock completions, does the reported `usable_n` reflect the raw number of parsed items? **No before source-score parity repair; yes after it.** The full 24-sample before/after logs are included verbatim as `evidence/gspc-missingness-20261201/before.eval` and `after.eval`, with exact SHA-256 hashes in `receipt.json`. Both are from Inspect AI 0.3.204, Python 3.11.15 on the M2 Mac. The mock-model output was always `Default output from mockllm/model`; it was not a real model's legal decision.

**RQ3:** Can a verifier using only raw sample score rows detect an inaccurate aggregate even if Inspect reports `status=success`? **Yes on these two logs.** `tools/score_integrity_gate.py` compares raw NOANSWER/explicit missingness markers against published `usable_n`, `unmeasured`, `accuracy_measured` and the pre-existing interval floor. It detects the earlier report and accepts the corrected one. This demonstrates one scoped integrity control, not a general solution to benchmarking errors, adversarial log forgery or independent issuer identity.

## Results — verified local readback

| Condition | Inspect execution status | Raw NOANSWER | Reported measured | Reported UNMEASURED | Accuracy quote | Source score parity |
| --- | --- | ---: | ---: | ---: | --- | --- |
| Original scoring logic + compatible decorator | SUCCESS | 24/24 | **24** (incorrect) | **0** (incorrect) | 0.000 (misleading) | **HOLD_MISMATCH** |
| Corrected scoring and explicit marker | SUCCESS | 24/24 | **0** | **24** | NaN / withheld | **PASS_SOURCE_SCORE_PARITY** |

The original public task claims unparsed answers should be UNMEASURED. The defect did not affect the raw sample score values, which remained 'N'; it affected aggregation. Merely changing the decorator fixes startup but **not** the denominator bug.

The correction adds `metadata={"csoai_unmeasured": True}` to every NOANSWER return in the four GSPC task modules and changes `_is_measured` to recognise either the raw sentinel or the metadata after Inspect's reducer. The distinction between a genuine numeric zero and an unmeasured converted zero is retained. Direct regression tests confirm a mixed input with one wrong, one correct and one missing result has usable_n=2, unmeasured=1, accuracy=0.5. The existing `usable_n >= 30` interval gate remains enforced.

**Additional smoke executions after correction (mock provider only):** governance 24 samples, measured 0 and unmeasured 24; XRAIV agentic 8 samples, measured 0 and unmeasured 8; GovBench aggregate 193 rows, measured 164 and unmeasured 29 from unkeyed fixture items. DefBench’s 45-sample mock run produced a numeric score, but it is a deterministic mock behaviour and MUST NOT be quoted as genuine model performance. All other per-slice intervals remain gated when the measured sample floor is not met. The full work is software conformance, not model capability science.

## New score-integrity release gate

Before reporting a public accuracy result or issuing any Council capsule about that result:

1. Verify the source evaluation file is complete, reports success, and has exactly the raw sample records claimed.
2. Independently recompute measured and unmeasured counts from *per-sample* scores; preserve explicit missingness metadata even if the runtime's reducer changes values.
3. Recompute accuracy from the measured subset; demand numeric parity within the predeclared tolerance. Hold accuracy when none are measured.
4. Respect the registered floor before publishing an uncertainty interval. Never infer sample size from a declared task total.
5. Fail closed on mismatch, absent scorer, incomplete log or unsupported aggregate. Publish an explicit discrepancy and correction rather than quietly replacing historical records.
6. Keep `signature=NOT_ISSUED`, `x402_payment=NOT_ATTEMPTED`, `independent_receiver=NOT_RUN` until separate issuer, transaction and recipient gates. A passing source-level parity check **does not** grant an authorisation or proof of scientific validity.

The new gate can be run as:

```bash
python3.11 tools/score_integrity_gate.py evidence/gspc-missingness-20261201/before.eval
# expected exit 2: HOLD_MISMATCH

python3.11 tools/score_integrity_gate.py evidence/gspc-missingness-20261201/after.eval
# expected exit 0: PASS_SOURCE_SCORE_PARITY
```

`tests/test_score_integrity_gate.py` enforces those actual before/after artefacts; `tests/test_gspc_metric_missingness.py` exercises the regression as unit controls.

## Where source-change, guardrails, GSPC, capsules and x402 compound

The previously merged **THR-01** research report in this repository independently compared real CISA KEV releases: 42 added CVEs, 76 modified records, no removals. That report correctly kept public capsule metadata and x402 catalogue rows separate from signing and payment acceptance. Today's SCORE-GATE-01 adds another independent limitation: **even a successful evaluator run is insufficient until source-level sample/aggregate parity is checked.**

A proposed chain, **not yet commissioned or proven end-to-end**, is:

```
CISA/advisory source edition change
  → human-scoped policy/control mapping
  → guardrail enforcement / actual tool postcondition
  → GSPC run with independently reconciled raw scores
  → existing Council issuer and canonical signed measurement capsule
  → separate outside receiver verification + correction lineage
  → optional x402 evidence delivery, only after actual payment/recipient receipt
```

This creates a falsifiable, transferable research question: *how much does the extra score-integrity and correction gate reduce stale or false assurance statements, and at what latency and cost?* Measure recall/precision for deliberately corrupted metrics, missed updates, downstream acceptance errors, p50/p95 processing time and reviewer load on a held-out benchmark. Do not call it a new secure cloud platform until verified execution boundaries, actual user consent and independent recipient tests exist.

## Negative controls, threat model and caveats

The test files include a valid mock result, unparsed results, explicit reduction to 0, a genuine wrong numeric score, a genuine correct score, and held statistics below the minimum-n floor. The earlier complete log is a negative control: the integrity gate intentionally rejects it even when the evaluator reports SUCCESS. An attacker with write access to both raw samples and reported aggregates could fabricate mutually consistent evidence; origin authenticity requires the **existing Council signature chain and independent witness**, not this gate. Raw data may be wrong or systematically biased even with perfect arithmetic. The scorer metadata is also controlled by the benchmark publisher and requires audit.

Remaining: real model runs and frozen datasets; policy source attribution; true NeMo/TrustyAI enforcement; adverse/benign controls; deterministic cross-runtime canonicalisation; Council signed capsule issuance and correction; actual x402 402 challenge and settlement; outside operator; human approval; privacy review; statistics for real performance. Do not substitute the current synthetic smoke tests for those gates.

## Public sources and related Council evidence

- Red Hat Developer, 12 Nov 2026: https://developers.redhat.com/articles/2026/11/12/agent-harness-engineering-separating-model-capabilities-enforcement
- Red Hat Developer, 16 and 23 Jul 2026: https://developers.redhat.com/articles/2026/07/16/layered-sandboxing-ai-agents-openshift-and-openshell and https://developers.redhat.com/articles/2026/07/23/why-your-ai-agent-needs-two-sandboxes-benchmark-data
- Red Hat Research, Fall 2026: https://research.redhat.com/blog/article/documentation-is-not-assurance-five-tests-for-ai-governance-that-works/
- NVIDIA NeMo Guardrails v0.25 documentation: https://docs.nvidia.com/nemo/guardrails/v0.25.0/home
- Council THR-01 live-source evidence: `docs/THR01_PUBLIC_SOURCE_EVIDENCE_REPORT.md`
- This experiment's exact source outputs: `evidence/gspc-missingness-20261201/receipt.json`, `before.eval`, `after.eval`, gate receipts.

**Editorial release policy:** This is a dated research report candidate pending maintainer review, CI acceptance and separate scientific/publication approval. Do not imply independent peer review, Red Hat/NVIDIA affiliation, x402 income or that model/agent safety was improved by the scoring fix.
