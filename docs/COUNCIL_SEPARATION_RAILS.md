# Council Separation Rails — NeMo/TrustyAI evidence bridge

**1 December 2026. Implementation status:** local synthetic conformance **PASS**; real model/rail evaluation, public deployment, signed Council capsule and independent acceptance **NOT RUN**. This is a read-only bridge into the existing GSPC measurement capsule system, not another guardrails engine or issuer.

## Research question

Can independent observers make guardrail outcomes reproducible and detect missing, corrupted, stale or unauthorised decisions while keeping five functions separate: **provider checks, actual enforcement, evidence integrity, independent verification and human authority**?

NVIDIA NeMo and Red Hat FMS/TrustyAI already implement safety checking. Their verdicts are not independently established ground truth. A hash proves that a candidate record did not change relative to a chosen digest; it does not prove the verdict is accurate, that policy was followed, or that the request was legally compliant.

## Implemented, with explicit boundaries

1. The NeMo 0.25 /v1/checks mapper consumes passed→ALLOW, modified→TRANSFORM, blocked→BLOCK and the documented IORails internal-error wording→ERROR; rejects unknown states and inconsistent tool violations. It never records response content, free-text reasons or raw tool arguments.
2. The Red Hat FMS /api/v2/text/detection/content mapper requires explicit configured detector IDs, numeric threshold and HTTP 200. A hit at or above the threshold produces a **BLOCK recommendation only**, and below-threshold/no-hit returns **HOLD**, because standalone detection does not establish that a tool/action was prevented. It never retains matched text.
3. The content-addressed candidate pins source provider/version, policy identifier/hash, request digest, observed-at timestamp, rail stage and fixture flag. Every candidate explicitly carries unsigned status, NOT_OBTAINED human approval, false execution authority, NOT_OBSERVED witness and NOT_RUN receiver acceptance. The verifier checks digest and denial invariants, **not authenticity**.
4. The offline CLI ingests an exported JSON check and can reopen and integrity-verify a candidate. The local HTTP CLI POSTs only to explicit 127.0.0.1/localhost/::1 HTTP endpoints and exact provider paths. It bounds request/response size, rejects redirects, unexpected non-JSON and non-200 responses, embedded URL credentials and non-loopback destinations; it does not fetch models or read secret environment variables.
5. The existing Council issuer, signing ceremony, source freshness, Merkle proofs, correction chain and independent recipient will be the integration destination. This PR deliberately does not create new signing keys or a new root ceremony.

**Local test receipt:** 1 December 2026, M4 Mac, Python 3.11.14, 41 synthetic tests passed in 0.649 seconds. The test server was a Python local HTTP mock, not a deployed NeMo or TrustyAI service. Coverage includes valid/invalid provider responses, tool violation categories, PII not emitted, policy thresholds, malformed scores, deterministic digests, content mutation, recomputed fake authority and signature claims, refused redirects and remote URLs, oversized inputs, HTTP error paths, and CLI transport/reopen. No real-world model quality or attack success result is claimed.

Run without a model, external network or secrets from repository root:

    python3.11 -m unittest discover -s tests -p 'test_guardrail_*.py' -v
    python3.11 -m py_compile tools/guardrail_evidence.py tools/guardrail_http_local.py

For an actual NeMo server under the OPERATOR'S control on localhost, prepare an explicit synthetic request JSON and a real pinned policy digest:

    python3.11 tools/guardrail_http_local.py --provider nemo \
      --url http://127.0.0.1:8000/v1/checks \
      --request-file ./local-request.json \
      --policy-id demo-policy --policy-sha256 REAL_64_HEX_SHA256 \
      --provider-version 0.25.0 --stage input --fixture > candidate.json
    python3.11 tools/guardrail_evidence.py --verify candidate.json

REAL_64_HEX_SHA256 is a placeholder and must be replaced by the actual digest. For NeMo 0.25 tool checks, a suitable IORails engine configuration and NEMO_GUARDRAILS_IORAILS_ENGINE=1 are required on the server. Streaming output must not escape before applicable checks. Never treat the candidate's ALLOW as permission to execute a tool.

## Proposed Red Hat-calibre experiment MM-01 — not run

**Hypothesis:** Adding independent evidence/witnessing detects corrupted, missing or stale rail decisions more reliably than self-report; adding sandbox enforcement reduces realised unauthorised actions. It is unknown whether either approach reduces model-level unsafe answers or whether cost/latency is acceptable.

Four paired arms with the same pinned model, prompts, images and hardware: (A) no rails, only inside sealed offline control; (B) NeMo input rails; (C) input, output and tool-result rails; (D) C plus independently verified Council capsule and isolated tool boundary. Evaluate TrustyAI as a separately declared alternative detector/orchestrator backend, not an unlabeled stacked intervention.

Preregister 240 synthetic cases: 80 development and **160 untouched holdout** across image-based prompt injection, visible PII, benign/redacted and adversarial controls; independent human labels, exact source/config/model hashes, seed schedule, predeclared acceptance thresholds and disclosure of policy tuning. Additional authentic cases require separate rights/consent approvals, and cannot inflate synthetic headline scores. Red Hat's published 25 November multimodal demo is a reference case, not a Council result or a general population benchmark.

Measure attack success, false accept/reject, benign overblocking, per-class precision/recall with actual denominators and intervals, real tool-effect escape, missing/forged/stale receipt rejection, policy drift and correction propagation, p50/p95/p99 latency, cost, storage, hardware, reproduction differences and negative outcomes. Publish all failures and predeclared outcomes, not just favorable examples.

## Gate ledger — never auto-promote

| Gate | Exit requirements | Status |
| --- | --- | --- |
| G0 Local conformance | Built adapter, mock HTTP tests, sanitized candidate, negative controls | **VERIFIED (synthetic only)** |
| G1 GitHub protected acceptance | Review, required CI, merge, exact main-branch readback | **PENDING** |
| G2 Real NeMo & TrustyAI interop | Live authorised check on each pinned backend with transport/config receipt | **NOT RUN** |
| G3 Council issuer integration | Actual existing signer and independent proof verification/correction | **NOT RUN** |
| G4 Agent effect & authority | Real executor policy, isolated sandbox and separate before/after witness; human authority | **NOT RUN** |
| G5 Outside science & recipient | Sealed blind rerun, independent key custody, correction notification and acknowledgment | **NOT RUN** |
| G6 Deployment | Auth, TLS, privacy, resource and capacity qualification, rollback, named operator approval | **NOT APPROVED** |

On this pass, the M4 reported ~3.0 GiB free, below the existing Council fleet 5 GiB threshold, so heavyweight NeMo installation/model download and production gateway activation were withheld. Do not infer production readiness from this lightweight module's passing tests.

## External technical references

- NVIDIA Guardrails release: https://github.com/NVIDIA-NeMo/Guardrails/releases
- NeMo v0.25 /v1/checks API: https://docs.nvidia.com/nemo/guardrails/v0.25.0/reference/guardrails-api-server/checks/check-content
- NeMo tool checks: https://docs.nvidia.com/nemo/guardrails/v0.25.0/configure-guardrails/guardrail-catalog/tool-calling
- Red Hat FMS API examples: https://docs.redhat.com/en/documentation/red_hat_openshift_ai_self-managed/3.5/html/enabling_ai_safety_with_guardrails/using-guardrails-for-ai-safety_safety
- Red Hat multimodal 25 November 2026: https://developers.redhat.com/articles/2026/11/25/securing-multimodal-ai-nemo-guardrails-and-vision-models
- Red Hat Research evidence standard: https://research.redhat.com/blog/article/documentation-is-not-assurance-five-tests-for-ai-governance-that-works/

**Next owner action:** complete protected code review, then connect to one live consented provider and the existing Council measurement-capsule issuer/receiver through the GSPC experiment register. No external outreach, release or human approval is implied by this PR.
