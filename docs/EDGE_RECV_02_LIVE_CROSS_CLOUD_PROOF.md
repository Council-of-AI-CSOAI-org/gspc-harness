# EDGE-RECV-02 — Real cross-cloud signed-evidence replay and outstanding global assurance blockers

**Research observation:** 5 December 2026, 02:14–02:19 UTC. **Authors:** Council engineering, with separate existing GSPC OpenShift source-health job credited as a distinct lane. **Evidence level:** live HTTP 200 and real cryptographic verification in Cloudflare and Red Hat OpenShift, source- and container-digest-pinned. **Not:** independent third-party control, append-only SCITT transparency, live root signing, complete GSPC model performance, or legal compliance.

## Abstract

The Council signed-corrections service has an independently verifiable, presently published 97-entry body, but the public site also serves dated root, feed, capsule, GSPC and regulatory records with different freshness and authority limitations. We created a **read-only standalone Cloudflare Worker** that verifies the 97-record body and Ed25519 DID key using native WebCrypto rather than Council's earlier Python validation path, then ran a separate one-off **Red Hat OpenShift** job using a pinned UBI 9 Node.js 22 image to independently recompute that same signature and compare it with the Cloudflare endpoint.

The result is a functioning, mutually checked cross-cloud service for **this one correction attestation**. It is not global end-to-end assurance. An existing OpenShift source-health job independently held public publication readiness because the public root and feed were stale under its explicitly configured internal policy. We preserve both findings side by side instead of converting a green cryptographic verification into an unsupported global green compliance state.

## Research questions

RQ1: Can a Cloudflare Workers runtime independently verify Council corrections without using the source API's own signature_check? **Yes, for the exact current Council 97-record signed body.**

RQ2: Does an independent Red Hat Node runtime verify the same actual public corrections/DID and agree with Cloudflare's live response under an immutable source-code reference? **Yes, one actual observed, successful OpenShift job.**

RQ3: Does this prove current global publication freshness, a transparent append-only log, fully rerun 34 axes, an accepted human correction, or a settled x402 payment? **No. An independently run existing OpenShift freshness job explicitly returned HOLD.**

## Exact execution and provenance

- GitHub: source PR #20 at https://github.com/Council-of-AI-CSOAI-org/gspc-harness/pull/20; merged commit **ca2c7885c6f1dfdf949fec8e4f330b1ddefd56d1**.
- Cloudflare: staging-only Worker csoai-evidence-receiver-staging; current version **02eb9013-85a1-466b-9ac0-0ae9866fe28f**; public endpoint https://csoai-evidence-receiver-staging.nicholastempleman.workers.dev/v1/verify/corrections.
- Worker deployment from that merged main commit via authenticated Wrangler OAuth on 5 December 2026. Startup time 1 ms (Wrangler report), package ~10.52 KiB. No keys, storage bindings, paid routes or production custom domain.
- Verified from both M4 and M2 host processes at 02:17 UTC: HTTP 200, 97 records, status PASS_PINNED_SOURCE_AND_SIGNATURE, Ed25519 true, signed content SHA-256 **5cd2f75a50c5396076e7eb09bd999e094b1f898fa3f76cf2512a15c660227574**. Body bytes differ across fetches because they include fresh verifiedAt fields; the signed-content digest is the correct comparison.
- Red Hat: namespace nicholastempleman-dev; single one-off job **csoai-edge-crosscloud-replay-20261205**, job UID **938bd23e-a9f1-4e65-8c0b-855864c19720**, ran 02:18:33–02:18:40 UTC, **Succeeded 1 / Failed 0**.
- Red Hat container: registry.access.redhat.com/ubi9/nodejs-22 pinned image digest **sha256:34fd500ecdf97c05416d23f85089e7b3ba55c6468ab3c97f54262a458c675524**. The job fetches verifier code at the exact GitHub commit and refuses a source code SHA other than **b8ad82fe80a13f2ecb4a58b91a6ca19797253f7945acb44aff6785c36aa261c2**. It checks real Council correction+separate DID source, verifies WebCrypto Ed25519, and compares the result with the live Cloudflare response. Both returned signature-valid on the identical 97-entry signed core.
- Full exact one-line Red Hat job JSON result, one-off Kubernetes job definition and selected metadata are archived at **evidence/edge-crosscloud-20261205/**. Job logs alone are not cryptographically attested by an external organisation, and Cloudflare/Red Hat are operated from Council-associated accounts.

## Scoped results

| Objective | Cloudflare Worker | Red Hat OpenShift | Conclusion |
| --- | --- | --- | --- |
| Actual public correction body and separate DID read | HTTP 200 internally | HTTP 200 directly | Two live source retrievals |
| Signed correction-body digest | 5cd2f75a... | 5cd2f75a... | Exact agreement |
| Ed25519 signature | PASS | PASS | Signature/data binding holds for current head |
| Record count | 97 | 97 | Exact agreement |
| Pinned code and runtime | GitHub PR #20 / Worker version | Pinned Git SHA and Red Hat image SHA | Reproducible provenance within stated bounds |
| Independent third-party acceptance | NO | NO | Still operator-controlled |
| RFC 9943 transparency receipt / non-equivocation | NOT VERIFIED | NOT VERIFIED | Still open |
| Real human charter approvals and successor root | NOT RUN | NOT RUN | Still open |
| x402 settlement, buyer receipt and real MEOK effect | NOT RUN | NOT RUN | Still open |

The earlier source-index experiment and PDF/Synthea data-poisoning fixtures remain useful for policy-scoped HOLD tests, but none was passed off as a live agent stop in this study.

## Contradictory operational signal correctly preserved

A **separate, pre-existing** OpenShift public-proof job, csoai-public-proof-readback-20261205, produced a dated read-only source observation at **02:14:40 UTC**. It returned HOLD_PUBLICATION_FRESHNESS_OR_SOURCE_SCOPE under its configured root 72-hour and feed 21-day freshness policy.

- Public root: **HOLD_STALE**, as_of 21 November 2026, age **315.05 hours**, 72-hour local policy. That is an issuer/publication freshness failure, not evidence that the cryptographic correction signature is invalid.
- Public external-use feed: **HOLD_STALE**, latest item ~39.93 days old against 21-day local policy. Old records are not necessarily incorrect, but cannot establish the desired recent use/adoption signal.
- Capsule index: served 10,629 declared capsules in 12 batches, as_of 30 November, **dated source**, not independently re-cleared for daily freshness.
- GSPC: 34 published axes, but not all independently remeasured on current models by that job.
- Regulatory source: dated as verified_as_of 12 September 2026, observed source age ~84 days; not evidence of current worldwide legal applicability.
- HITL public status: state is a surface, not proof of a real authorised human decision.

The job log is archived unmodified as existing-public-health-job.json; it belongs to the pre-existing operations lane and is **not credited as this study's newly authored monitor**. No duplicate scheduler has been added.

## Security architecture and moat hypothesis

The useful defensible layer is a portable, independently testable **evidence acceptance boundary** that works across vendors and is aware of changing upstream sources: immutable source edition and licence, dataset/record provenance, GSPC raw-score parity, real tool postcondition, authenticated human authority, correction lineage, issuer signature/receipt, separate recipient acceptance and optional x402 settlement/delivered-byte match.

Cloudflare is suitable for the low-latency stateless verification edge. Red Hat OpenShift is suitable for separately credentialed runtime checks, sandboxed control enforcement, scheduled source monitoring and agent postcondition verification. Both systems can consume the same public evidence; neither can assign an absent human approval or retroactively establish an independent transparency witness.

To make a credible RFC 9943 SCITT claim, Council would need COSE statements/receipts compliant with applicable RFCs, a registration policy, append-only/non-equivocating verifiable data structure, key lifecycle, and independently verified consistency across distinct heads. **Legacy Ed25519-signed JSON alone is not that standard.**

## Release and acceptance gates

P0 **Restore public evidence freshness without fabricating a new root:** qualified publisher/root owner diagnoses why the root is >72h old, independently verifies canonical inputs and human/release gates, issues the *existing* root ceremony only when actually authorised, then measures a fresh readback. Keep previous root and corrections intact and visible.

P0 **Reconcile existing feed and corpus:** current producer/owner records the relevant source editions, updates genuinely changed sources, and keeps old/missing material as dated or UNMEASURED. Do not infer customers from registry downloads or x402 challenge traffic.

P0 **Strengthen outside verification:** an unrelated organisation must independently verify consecutive correction heads, signed key rotation, receipt inclusion/consistency and actual recipient correction acceptance. The present two cloud venues are under the same operator.

P0 **HITL and MEOK safe-stop:** bring an authenticated human-approved scope/expiry/recusal receipt into the real enrolled executor boundary and separately observe a denied tool effect. Simulated votes and mock actions are not qualifying evidence.

P1 **Make the product usable internationally:** publish a small vendor-neutral, schema-versioned receiver kit and method-specific test vectors; compare against RFC 9943, OCI/SLSA/Sigstore, MLCommons Croissant and W3C PROV-O without calling the formats interchangeable. Consider Red Hat TrustyAI/NeMo and OpenShell integrations as replaceable enforcement providers.

P1 **Evidence product economics:** maintain free independent verification and charge, after actual acceptance, only for costly issuance/refresh, supported correction and monitored evidence subscriptions through appropriately verified x402 transactions. No sale of a compliance grade or signature as a universal warranty.

P1 **Operational reliability:** Cloudflare staging still needs WAF/rate limits, spend budgets, source outage/rotation alerts, runbook and safe decommission; Red Hat development cluster needs proper quotas and continuous-resource monitoring. Neither should be promoted to regulated production on the basis of this report alone.

## Independent reproducibility

The merged edge verifier test suite, 22 WebCrypto positive/negative cases, ran on GitHub Actions Node 22 and 24 with successful CI. The OpenShift one-off job source and exact logs are pinned in this repository. A reader can re-run the same safe read-only source check with a fresh namespace/consented infrastructure and compare the resulting signed core digest. The source snapshot may legitimately change after the study date; a new head should trigger human-scoped continuity review rather than be labelled malicious by default.

**Primary references:** IETF RFC 9943 (https://www.rfc-editor.org/rfc/rfc9943.html), Cloudflare WebCrypto (https://developers.cloudflare.com/workers/runtime-apis/web-crypto/), Red Hat defence in depth (https://developers.redhat.com/articles/2026/05/14/every-layer-counts-defense-depth-ai-agents-red-hat-ai), and existing Council GSPC source reports (CORRECT-01, EMERG-01, THR-01).

**Publication status:** technical readback with reproducible code and bounded public evidence; not a peer-reviewed external standard or assertion of universal regulatory conformity.
