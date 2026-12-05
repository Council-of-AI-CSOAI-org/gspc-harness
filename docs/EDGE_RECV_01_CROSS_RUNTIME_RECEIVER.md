# EDGE-RECV-01 — Independent Cloudflare/WebCrypto evidence verifier

Research date: 5 December 2026. Evidence class: implemented and tested source verification; staging deployment evidence must be separately observed. This is not an outside-organisation acceptance or signed SCITT receipt.

## Research question

Can a different runtime and cryptographic implementation independently verify Council's publicly published correction bytes against a pinned did:web key, and reject any undocumented body, issuer-key or source-head change without relying on the source service's self-reported VALID field?

The IETF RFC 9943 SCITT architecture requires append-only, non-equivocation, replayability and transparent issuer registration for a proper transparency service, and clarifies that signed statements may still be false. Council's current public correction service explicitly does not assert an append-only storage guarantee. A lightweight edge receiver should honestly expose this limitation, not relabel a legacy signed JSON body as a SCITT Receipt.

## Pinned original data and method

The original archived Council correction source (1 December) contains 97 records. Its signed body is exactly 259,333 bytes under the issuer-published Python legacy rule: recursively sorted JSON object keys, compact separators and ASCII-only escaping, with six explicitly excluded unsigned response-wrapper fields. Independent JavaScript/WebCrypto canonicalization reproduces body SHA-256 5cd2f75a50c5396076e7eb09bd999e094b1f898fa3f76cf2512a15c660227574.

The DID is did:web:csoai.org#board-attestation-1, with pinned Ed25519 verification key 9367cf59be9cb72bbc9796adf056201ec1c58adfeaa13f83b2c5b754d6c20170. The verifier checks both signed-body digest/length and the Ed25519 signature over the attestation object, using native WebCrypto, not the Python cryptography package. It compares the retrieved DID JWK with the pinned key and refuses unexpected key rotation.

A changed body with the old signature fails its digest. An authorised new signed head is cryptographically verifiable but flagged HOLD_NEW_HEAD_REVIEW_REQUIRED until a separate human and consecutive-head consistency check. Unsigned fields, including response correction_latency, cannot be cited as covered by the signature.

## Experiments

The local Node suite verifies the archived 97-record real public source and 22 independent positive/negative conditions: original digest/signature, false self-reported signature check, altered correction, deleted/duplicate records, altered signed attestation, forged Ed25519 bytes, DID key substitution and duplication, unapproved key rotation, changed pinned head, altered unsigned latency, and request-route/SSRF/network/replay failure handling.

Result at implementation: 22/22 local tests pass; exact signed-body SHA agrees with the established Python verifier. These are cryptographic interop and defensive software controls, not live model benchmark results, true standalone security testing, customer acceptance or scientific peer review.

## Deployment and threat model

The Cloudflare Worker serves /v1/health and /v1/verify/corrections; it fetches only two compiled-in public Council HTTPS URLs with bounded read size, no redirect following, strict status/type checks, ten-second upstream timeout and no storage writes or action execution. It cannot accept an arbitrary URL from a request. If either source fails or changes incompatibly, it returns HOLD (never a fabricated PASS).

The two independent implementations run in different software stacks (Python/cryptography and JavaScript/WebCrypto), but both are controlled by Council-related operators. Cloudflare edge distribution is availability and interoperability, not external independence, regulator approval, append-only proof or actual authority. Cloudflare's public WebCrypto documentation confirms native Ed25519 verification in Workers.

Red Hat OpenShift is more suitable for future authenticated tool-level enforcement, sandboxed agent execution and independent postcondition witnessing. Cloudflare is a practical stateless verification edge. This division avoids duplicating NeMo/TrustyAI, Council's existing signer, or the GSPC scorer.

## What global defensibility actually requires

The differentiation is not a universal claim that all models/axes/legislation are continuously measured. It is a portable, correct-by-construction acceptance contract that foreign recipients can independently implement: edition and source hash, precise result scope, raw-score parity, policy/charter authority, issuer signature, independent correction history, receiver proof, and x402 payment/delivery as separate gates.

To claim SCITT conformance, Council would additionally need standards-compatible COSE Signed Statements and RFC 9942 receipts, an actual registration policy and append-only non-equivocating VDS, plus independently verified consistency/replay tests. The present legacy JSON signature does NOT meet that standard merely by using Ed25519.

## Acceptance and release constraints

Code tests and protected CI, then actual Cloudflare staging deployment and HTTPS external readback. No production custom domain before reviewed rate limit, monitored costs, failures, signer-version changes and privacy. Another operator must reproduce the key/root signatures and a real correction on an independently controlled recipient; human WG charter approval and root signing require their actual owners. Customer adoption, global compliance, fee income, model-safety efficacy and x402 settlement remain unproved.

Primary sources:
- Cloudflare Workers WebCrypto: https://developers.cloudflare.com/workers/runtime-apis/web-crypto/
- IETF RFC 9943: https://www.rfc-editor.org/rfc/rfc9943.html
- Red Hat defensive layering: https://developers.redhat.com/articles/2026/05/14/every-layer-counts-defense-depth-ai-agents-red-hat-ai
- Existing Council original Python receipt: docs/CORRECT_01_INDEPENDENT_SIGNATURE_AND_APPEND_ONLY_BOUNDARY.md
