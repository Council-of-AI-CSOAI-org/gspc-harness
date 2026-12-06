# Cloudflare edge evidence receiver — staging

This is a standalone **read-only** JavaScript/WebCrypto verifier of the existing Council corrections attestation and separately published did:web Ed25519 key. The issuer's Python verification output is not trusted as a source of authority.

## Exact interfaces

GET /v1/health: executable liveness only. A healthy response does NOT imply current upstream evidence was verified.
GET /v1/verify/corrections: fixed-source HTTPS read of the publicly available 97-record Council corrections snapshot and separate DID document. Canonicalize the issuer's legacy Python sorted/compact/ASCII JSON body, recompute SHA-256, verify the detached Ed25519 attestation through the separately retrieved DID key and check the pinned 1 December head. The response exposes no correction text or raw patient information.

Wrong URLs, query strings, methods, redirects, non-JSON responses and large/failed source requests are rejected. No dynamic target URLs, private keys, model inference, x402 transactions or signed root operations.

A new signed source head is placed in HOLD_NEW_HEAD_REVIEW_REQUIRED even if signature verification passes. The source may have been legitimately updated, but such an update is not automatically accepted without a version/correction lineage check.

## Reproduce

From edge-receiver directory: node --test test/*.test.js

This uses archived public source bytes from ../evidence/corrections-attestation-20261201. No npm install is needed. CI repeats the exact independent WebCrypto and negative controls on Node 22 and 24.

## Deploy only to staging

From repository root: wrangler deploy --config edge-receiver/wrangler.jsonc

No production route, domain, cron, storage or binding is configured. Staging activation remains a separate deployment and URL readback step. Record exact observed URL, HTTP response, content SHA and timestamp after deployment. The staging Worker remains Council-operator-controlled even if deployed to a different cloud runtime; it is not a third-party witness.

## Precise limitations

The issuer's legacy JSON attestation is not RFC 8785 JCS, COSE or an RFC 9942/9943 SCITT Receipt. Issuer authenticity is not evidence of the truth or completeness of its claims, independent append-only history, actual human approval, GSPC science or on-chain settlement. No public compliance certificate is issued. Cloudflare WAF/rate limiting and billing limits need review before any high-traffic production release.

See docs/EDGE_RECV_01_CROSS_RUNTIME_RECEIVER.md for methods, threat model, test results and qualifications.

## Council evidence-acceptance product (staging only)

This existing Worker also serves a free public **source/claim readiness** surface that other Council products can consume without another scheduler or signing key:

- GET / : readable white/green evidence status page. HTTP 200 means the *page* loaded, not a successful assurance decision.
- GET /v1/assurance/readiness : structured csoai.public-evidence-acceptance/0.1 JSON. **HTTP 409 is the intentionally correct status while new evidence signing, high-risk action execution and x402 paid claims are held.** A source verification failure returns 503 with no positive claim.
- Existing GET /v1/verify/corrections : cryptographic verification of the published 97-entry signed corrections source.
- GET /v1/health : code-health only.

The readiness request fetches only fixed public source URLs. It reports separate cryptographic correction validity, root 72-hour and RSS feed 21-day freshness, publisher capsule count, 34 historical GSPC axes and daily report held-axis IDs, last verified regulatory source date, and the limitation of public HITL identity data. The full raw sources are **not** returned to consumers; only source URLs, source-body SHA-256 fingerprints and narrowly scoped derived data.

**Consumer integration rule:** Never interpret HTTP 200/green correction signature as global approval. If the JSON status is not an independently authorised release verdict, deny consequential action, paid evidence delivery and new root/capsule publication; read-only monitoring can continue. This staging API itself has *no authority to emit a production release verdict*. Refer to docs/ASSURANCE_ACCEPTANCE_V1_REPORT.md for the research protocol, negative controls and still-open identity/issuer/recipient gates.

Use the page and JSON freely for citizens, researchers, regulators and prospective evidence members. No paid x402 settlement, qualified human review, MEOK intervention or regulatory conformity has occurred merely because the status endpoint returns data.

## EvalHub OCI evidence replay

Run the offline adapter with Node 22 or later. Supply the job ID retained at submission, the later job-status response, and the **unmodified bytes** of the OCI card manifest and card layer saved by digest. The selected job ID comes from the submission record. The manifest digest comes from the status response. Pretty-printing the two OCI objects changes their digests.

```sh
node edge-receiver/bin/appraise-evalhub.js JOB_ID job-status.json raw-manifest.json raw-card.json
```

The adapter compares the API manifest digest, card layer size and digest, job association, reported run state, the reported model and benchmark configuration, and all benchmark results including repeated runs. A failed or cancelled benchmark may have only a status row. A completed benchmark still requires its result row. A matching export is `REVIEW_ONLY`. An unavailable or conflicting record is `HOLD` with CLI exit code 2. A completed run remains recorded when export evidence is unavailable. A partial run is explicitly marked `partially_failed`.

The output is an appraisal of locally supplied producer records. Job authority, authenticated source identity, runtime evidence, dataset provenance, benchmark validity, human review and payment require separate evidence. The read-only Worker and its existing release gate are independent of this offline adapter. The adapter reads the card artifact; config, bundle index and benchmark artifact appraisal are outside this entry point.

The receiver tests also replay retained bodies from EvalHub commit
[`9c1660e`](https://github.com/eval-hub/eval-hub/tree/9c1660e0904d094b9f849fd90c798295cc138ec3)
with OCI Distribution 3.0.0 and ORAS 1.3.1. The upstream local adapter was exercised for a completed export, a partial run with one failed benchmark, a completed run with no export requested, and a completed run whose card manifest PUT was deliberately refused by a loopback test relay. These are fixture scores from the actual service and registry path. They do not measure model performance.
