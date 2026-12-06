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

## Detached evidence research self-test
GET /v1/research/detached-selftest (also HEAD) verifies two fixed already-public historical MCD1 vectors in the existing staging Worker: the singleton batch and largest 54,216-byte capsule. Uses the exact WebCrypto core from Council #5331 at ecb4dc3bf52c217f8881b868399da6a685882bcd and exact signed Dec 4/5 checkpoints. No caller-selected source, body, proof, checkpoint or URL, no upstream network calls, no new storage, binding, signer or authority. A passing response establishes execution of the fixed historical sample, not current measurement validity, live body availability, independent acceptance or SCITT registration. The existing readiness route remains HOLD and signing/payment remain forbidden. Query/write/unknown routes follow the existing protections. Retained fixture contains two already-public historical bodies for deterministic testing only; raw body bytes are not returned by the endpoint. See Council #5331 for the full corpus and reproducible fixture generation. Do not treat this as a general-purpose public proof API.
