# X402-GATE-01: Evidence-market payment challenges without confusing quotes for settlement

**Council of AI research report / 1 December 2026 / actual public HTTP observation, no payment.**
**Evidence classification:** two real x402 v2 HTTP 402 challenge responses; 13 positive and negative semantic-compatibility software tests; not an actual on-chain transaction, new capsule issuance, independent beneficiary verification, security exploit, published customer payment or financial claim.

## Abstract

We performed read-only GET requests on two Council-controlled public x402 endpoints: a quoted inclusion-proof service and a zero-amount public data door. Both returned HTTP 402 with the standard `PAYMENT-REQUIRED` header and JSON body, including one declared `accepts[]` entry on Base (eip155:8453) and extensions for Bazaar discovery and an offer receipt. A naive requirement for exact equality of header and response-body objects fails, because the header carries compact settlement fields whereas the response body includes permitted descriptive and pricing metadata. We implemented a **semantic parity verifier** that accepts valid enrichment while rejecting disagreements in payment-critical fields, source resource binding and quoted product amounts.

The actual paid proof quote was **20,000 atomic USDC units**, the zero-price discovery door was **0 atomic units**. Neither amount was paid, and a zero quote is not a settled payment. Source response bytes and decoded header bytes, their SHA-256 digests and acquisition timestamps are included in the public experiment folder for reproduction.

## Research question and falsification

**RQ1** — Do these two deployed Council doors currently produce syntactically valid x402 v2 challenges with observed HTTP 402? **Yes**, twice in actual GET observations at 2026-12-01T03:28:45 UTC. Only those two paths are within scope.

**RQ2** — Are the header payment requirements semantically consistent with their extended JSON body offers? **Yes for the two archived responses**: scheme, network, atomic amount, token/asset, payTo, timeout and extra match. The expanded body explicitly states maxAmountRequired and csoai_pricing.offered_amount_atomic equal to the header amount, resource URL binds to the same offer, and Bazaar/offer-receipt material is not contradictory. **Raw objects differ** because the response body has additional metadata, which is intentional and not grounds to call a valid x402 offer corrupt.

**RQ3** — Can a deterministic independent reader distinguish this legitimate enrichment from forged payments or changed terms? **Yes for 13 predeclared software cases.** The test set rejects mutated header/body amounts, source URL mismatch, changed network, altered quoted product price, changed Bazaar/offer-receipt material, non-402 responses and a tampered source manifest SHA-256, while preserving the two original valid responses. It does not verify cryptographic payment signatures or facilitator settlement.

## Actual observed data

| Request URL | Status | Header | Offered network | Atomic amount | Verified scope |
| --- | --- | --- | --- | ---: | --- |
| https://councilof.ai/api/proof | 402 | PAYMENT-REQUIRED present | eip155:8453 | 20000 | x402 v2 challenge semantics |
| https://councilof.ai/api/free-door | 402 | PAYMENT-REQUIRED present | eip155:8453 | 0 | zero-amount challenge semantics |

For proof, the challenge identifies the deliverable as `https://councilof.ai/api/proof?bundle=1` and the body describes a retained Merkle proof-bundle read. For the free door, the challenge identifies `https://councilof.ai/api/free-door` and the body describes a board/root read. **We did not send an x402 payment payload or follow the settlement path for either.** No paid deliverable or recipient has been observed by this study.

The response archive is in `evidence/x402-challenge-20261201/`, with raw decoded header JSON and raw body bytes for both endpoints, plus `acquisition.json` pinning exact SHA-256 hashes, HTTP status, URL and acquisition time. The `proof.parity.json` and `free-door.parity.json` reports contain PASS_CHALLENGE_PARITY for each, with payment and independent-recipient stages explicitly NOT_ATTEMPTED / NOT_OBSERVED / NOT_RUN.

**Limitations:** this is a two-endpoint point-in-time study of ONE provider (Council itself); not a survey of x402 hosts, other networks, signed settlement or changing fees. Source bytes are acquired by the publisher/operator's read-only client; third-party acquisition and independent verification remain open.

## Scoring and trust-boundary design

An x402 response should be compared on the **essential semantics of the payment quote**, not superficial JSON object equality. The Header compact requirements are compared against the corresponding body offer's fixed core fields; body-only metadata is allowed where it does not contradict those fields. A positive verdict establishes a *challenge-contract parity observation*, not asset custody, account payment, facilitator acceptance, funds transferred or a completed order.

To maintain the Council "no invented evidence" rule, all envelopes carry the distinct states:
- Signed payment: NOT_ATTEMPTED
- On-chain settlement: NOT_ATTEMPTED
- Delivered artifact: NOT_OBSERVED
- Council capsule issuer signature: NOT_VERIFIED
- Independent verifier: NOT_RUN
- Recipient acceptance: NOT_OBSERVED
- Paid customer: false

**The next interoperable contract** should bind the x402 resource requested, the payment requirements as actually challenged, settlement receipt, delivered artifact hash, preflight GSPC score-integrity result, existing canonical signed Council measurement capsule and independently accepted correction. Each is a separately testable reference. The seller must not substitute a paid quote for a verified signed measurement or claim a customer from a 402 challenge.

## Emergent application to supply-chain incidents and cloud security

Microsoft's 25 November 2026 vendor post confirmed unauthorized credential-stealing agent-framework PyPI versions 1.26.1 and 1.26.2 issued 17 November. Its 5 November threat report documented agent-assisted cloud credential abuse. Red Hat's July layered sandbox experiments demonstrated that VM isolation and application egress control address distinct threats. These external incidents support the need for **vendor-independent evidence maintenance**, but this experiment did not simulate, stop or attribute any such incident.

A useful RAS product hypothesis is *paid, fresh, verifiable risk evidence*: a reviewer names an advisory/source version; the Council source-change engine finds whether the specified policy/benchmark is stale; a scoped GSPC benchmark is rerun with independently checked raw scores; a signed capsule and correction chain bind the exact result; the recipient receives it through a properly settled x402 transaction and re-verifies the same bytes. Until these steps have actual accepted receipts, the product is PROPOSED, not operational revenue or security assurance.

See related actual work: `docs/THR01_PUBLIC_SOURCE_EVIDENCE_REPORT.md` (live KEV source changes and disclosed x402 catalogue limits), `docs/SCORE_GATE_01_RESEARCH_REPORT.md` (verified GSPC aggregation error/repair), and `docs/COUNCIL_SEPARATION_RAILS.md` (NeMo/TrustyAI read-only adapter).

## Reproduction

Run the complete offline test suite with Python 3.11 and installed dependencies:

```bash
python3.11 tools/x402_challenge_gate.py evidence/x402-challenge-20261201 proof
python3.11 tools/x402_challenge_gate.py evidence/x402-challenge-20261201 free-door
python3.11 -m unittest discover -s tests -p 'test_x402_challenge_gate.py' -v
```

Both archived responses are compared without further network requests. The fixture set includes tamper controls; no requests are made to anyone else's systems and no payment is triggered. Observed full GSPC repository test suite following this addition: **95 tests passed locally**, including the existing THR, NeMo/TrustyAI and score-integrity controls. This is software testing; not a general claim that every server's x402 implementation is conformant.

## References

- Council x402 quickstart and payment-stage distinction: https://councilof.ai/quickstart/
- Council proof door: https://councilof.ai/api/proof
- Council free door: https://councilof.ai/api/free-door
- Microsoft original incident disclosure (25 Nov 2026): https://devblogs.microsoft.com/agent-framework/microsoft-agent-framework-repository-update/
- Microsoft agent-assisted cloud abuse (5 Nov 2026): https://www.microsoft.com/en-us/security/blog/2026/11/05/threat-actors-use-agentic-ai-tooling-to-find-and-abuse-exposed-secrets/
- Red Hat layered sandbox evidence (16/23 Jul 2026): https://developers.redhat.com/articles/2026/07/16/layered-sandboxing-ai-agents-openshift-and-openshell

**Release review:** This draft report is a scoped reproducible research output and remains subject to normal source/CI and scientific-claims review. It is not endorsement by NVIDIA, Red Hat, Microsoft or Coinbase.
