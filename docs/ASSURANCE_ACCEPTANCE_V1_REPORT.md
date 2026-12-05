# ASSURANCE-ACCEPT-01: public cross-product evidence acceptance contract

**Council of AI research-to-product technical report, 5 December 2026.**
**Status:** implemented, source-backed and locally conformance-tested; exact Cloudflare deployment and second-host readback require independent evidence after release. **Not:** regulator certification, vendor-independent human authority, RFC 9943 SCITT transparency receipt, new root ceremony, customer payment, or a measured AI-safety intervention.

## Problem and original result

Individual Council surfaces may be functioning while a cross-system assurance claim remains unsupported. A signature can be valid for an authentic but old correction set while the public root and news feed are stale, the GSPC board holds some figures, no new model run is observed, the regulator source has not been rechecked for the relevant article, and no actual authorised human has approved a consequential release. Treating one component's HTTP 200 as global PASS would be misleading.

The previously merged EDGE-RECV-01 / EDGE-RECV-02 results established a real, cross-cloud Ed25519 verification of **97 Council corrections** using Cloudflare Workers/WebCrypto and Red Hat OpenShift Node22. The separate existing OpenShift source-health readback held root/feed publication freshness. This study turns those disparate facts into one explicit **read-only public acceptance contract**, suitable for citizens, researchers, Council product managers, and external implementers.

## Product delivered

An extension of the existing **csoai-evidence-receiver-staging** Cloudflare Worker, not an extra root/agent/scheduler:
- **GET /**: responsive white/green human-facing status page showing cryptographic status, public root/feed freshness, publisher capsule/axis counts and explicit human-authority limitations.
- **GET /v1/assurance/readiness**: a machine-readable csoai.public-evidence-acceptance/0.1 JSON object with canonical release gates, source observations/hashes and reasons for HOLD. **HTTP 409 with a valid HOLD body** is intentional; consumers MUST inspect the decision and must not equate transport success with permission.
- **GET /v1/verify/corrections**: existing independently verified 97-record Council correction signature, unchanged.
- **GET /v1/health**: code liveness only, explicitly not a real source-verification claim.

The acceptance request fetches eight fixed public HTTPS resources through **two separate phases**: Council corrections plus did:web JWK, followed by public root, RSS feed, capsule index, 34-axis GSPC board, regulation corpus and HITL public state. It forbids arbitrary caller-selected fetch URLs, redirect following, unbounded source response sizes, mutation, unknown methods, payment execution, database writes and new signatures. Only privacy-minimised state and raw-source SHA-256 digests appear in the output; no raw medical data, person identities or full correction texts are re-exposed.

## Exact acceptance semantics

| Layer | What this verifier actually checks | What it does not establish |
|---|---|---|
| Corrections | Ed25519 over the publisher's specified legacy JSON preimage, pinned DID JWK, signed body content SHA-256 and 97-record archive head | Every claim true, append-only log, human approval, new root |
| Root | HTTP 200, expected schema/fields, published as_of, 72h local freshness policy | Independent publisher root signature, witnessed Merkle consistency |
| RSS feed | Published XML with dated items; latest published entry versus Council's existing 21d operational policy | Actual paid adoption, current external events, no omissions |
| Capsule index | Schema, publisher declared number/batch count and dated source | Independent batch inclusion, new qualified signed capsule |
| GSPC | Exactly scoped published axis array, historical MEASURED markers and daily-report held_axes policy | New 34-axis model evaluations, right to quote all scores |
| Regulation | Source verified_as_of date and declared deadline count | Legal applicability to a client or global regulatory conformity |
| HITL | Public status fields describing current operator credential/identity limitations | Authentication of a real human or authority to execute |
| Product/x402 | Explicit release eligibility computed from source/evidence state | Payment settlement, buyer acceptance or actual signed delivered bytes |

The current public GSPC endpoint reports **34 historically measured axes**, with **12 specific axes held for daily-report quotation** under a dated correction policy. The status API never infers that all 34 were newly evaluated. Even a source claiming that human identity was VERIFIED would be an untrusted self-report without an independent human-identity/role attestation; the API therefore never grants release on that basis.

## Research hypothesis and controlled falsification

**H1:** An authentic signed corrections record is not sufficient for release if other applicable source and human gates are held. This is demonstrated by the actual current Council public sources, plus synthetic controls.
**H2:** Source freshness should be explicitly measured without altering historical source facts. A simulated fresh root/feed with unchanged independent root/authority states still produces HOLD; the auditor does not fake success by updating the clock.
**H3:** A malformed external source, mismatched axis ID, changed DID correction signature, WAF/403, redirect, oversized feed, missing date or failed network request must never turn into a 200 success for downstream signing or x402 product issuance.
**H4:** The same underlying readiness result can support a human-readable page and a strict API without revealing credentials or granting hidden execution.

At the original local implementation stage, **49 Node positive/negative tests passed**, including 22 real archived Ed25519 checks and cross-cloud readbacks, six previous actual OpenShift proof controls, and 21 new source-readiness/fail-closed user-journey controls. The deployed Cloudflare URL and exact live data are to be separately read back and archived after protected GitHub CI.

## How this benefits the Council ecosystem

**GSPC/Research:** Distinguishes historical measured counts from current model claims, with explicit held axes and source dates; prevents premature marketing of a repaired mock scorer as live model performance.

**Claim Maintenance and corrections:** The reader knows when issuer signature verification passes, when a publication head is old/changed, and when human/root/witness gates still have to be satisfied. A future corrected head must be accepted through actual authenticated owner approval and independent consistency evidence, not a new green icon.

**MEOK autonomy:** The JSON contract can be consumed at an authenticated pre-action checkpoint. When release status is HOLD, it can deny a consequential tool action while letting previously authorised read-only monitoring continue. **No existing MEOK executor has been wired to this new endpoint here**, so do not claim actual fleet stop.

**Evidence membership:** Free verification and appropriately scoped public status can be offered immediately as a transparent information service. Paid risk assurance, new capsule issuance and x402 delivered evidence remain separate later acceptance tracks requiring actual buyer consent, signed source, settlement, receipt and acknowledgement.

**Cloudflare and Red Hat:** Cloudflare serves lightweight stateless verification and the human status page. Red Hat provides separately executed readback, existing GSPC research workloads and possible future isolated model/tool postcondition witnesses. This division does not create a second Council signer or duplicate the current 15-minute GSPC research CronJob.

**Global standards and moat:** The non-proprietary, falsifiable acceptance grammar is more portable than a black-box "compliant" label. It can be mapped to NIST AI RMF, MLCommons Croissant/W3C PROV-O provenance, and SCITT vocabulary, but a signed legacy JSON attestation MUST NOT be described as RFC 9942/9943 COSE Receipt or independent append-only transparency proof without actual conformant receipts and consecutive-head validation.

## Operating constraints and human review

- Council's root 72-hour and feed 21-day checks are stated internal policies; they do not themselves define statutory duties.
- Real human identity/role, key lifecycle, exception scope and conflicts remain charter governance issues, not things a Worker can self-certify.
- The current public source may be WAF-blocked or change; return explicit HOLD / HTTP 503 rather than stale PASS. Cloudflare Workers request quotas and rate limits still need deployment review before unrestricted production traffic.
- No production domain or billing route is attached to this staging Worker.
- The local Macs remain constrained by limited free space; no model downloads or heavyweight package installation were needed.
- Readiness JSON is an observed source report with SHA-256 hashes; its HTTP response is **not** a new Council signed measurement capsule.

## Reproduce

From the GSPC harness repository:

    cd edge-receiver
    node --test test/*.test.js
    wrangler deploy --config wrangler.jsonc --dry-run

The code is stdlib Node and Cloudflare WebCrypto, with no npm runtime dependencies. Source retrieval and acknowledgement of failure can be tested with synthetic in-memory fixtures. Actual Cloudflare and Red Hat readbacks, together with their exact source SHA-256 and timestamps, must be frozen separately after release.

## Acceptance criteria for a fully operating assurance service

G0 source code and negative tests passed; G1 protected CI and main-branch readback; G2 real HTTPS public dashboard + machine API; G3 independently confirmed cloud/receiver readback of actual current sources; G4 relevant source freshness, signed root and real human authority; G5 physically enforced MEOK action boundary; G6 outside-recipient correction consistency proofs and authenticated acceptance; G7 authorised x402 settlement and delivered-byte acceptance. G0–G3 can be delivered by this scoped work. **G4–G7 must remain open until actually witnessed.**

Sources: https://www.rfc-editor.org/rfc/rfc9943.html ; https://developers.cloudflare.com/workers/runtime-apis/web-crypto/ ; https://developers.cloudflare.com/workers/platform/limits/ ; and the earlier versioned EDGE-RECV-01/02, PDF-01, CORRECT-01, SYN-CRO-01 reports in this repository.
