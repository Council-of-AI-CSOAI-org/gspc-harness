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
