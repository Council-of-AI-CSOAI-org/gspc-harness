# EMERG-01 — Integrated security-evidence readiness experiment

1 December 2026 | Council of AI | Executed source-bound archival conformance study | NOT PRODUCTION ACCEPTED.

## Research question

Can Council's existing security-advisory drift, control impact, raw GSPC score integrity, published capsule metadata and actual x402 payment quotes be composed into an independently inspectable *fail-closed* readiness assessment without turning individual partial successes into a false end-to-end success claim?

## Observations

- Real CISA KEV snapshot comparison (THR-01): 42 added and 76 modified CVEs, with 0 removed between the two pinned 2026 releases. This does not identify affected real-world systems or prove remediation.
- THR-01 synthetic policy/source mapping: at least one changed-source control requires review; many changed CVEs are unmapped. Mapping is explicitly synthetic, not an approved organisational security posture.
- Council index metadata: 10,629 capsules in 12 declared batches, with five adapters NOT_UPDATED at the source snapshot date. These are publisher metadata observations, not new independent signature checks.
- Genuine Inspect mock run (SCORE-GATE-01): 24 raw NOANSWER completions; corrected reported 0 measured, 24 unmeasured. It is evaluator arithmetic evidence, not language-model quality.
- Live Council x402 v2 HTTP 402 snapshots (X402-GATE-01): two consistent challenges quoted 20,000 and 0 atomic USDC units; no buyer payment, actual settlement or delivered signed artifact.

## Actual composite test

The implemented gate at tools/assurance_chain_readiness.py reads and verifies the archived primary THR-01, synthetic control impact, raw Inspect log and exact x402 402 response bytes using the previously merged verified components. It pins source-mapping provenance, recomputes raw-score parity, validates challenge semantics and enforces that no human approval, issuer signature, actual settlement or recipient acceptance may be inferred from any earlier step.

Result: HOLD_REQUIRED_ADVANCED_GATES; production_ready=false; approved_to_charge=false; new_capsule_signed=false; independent acceptance NOT_OBSERVED.

Ten local integration controls passed, including original source consistency, tampered source digest, falsified source-to-control binding, the old wrong score denominator, a fake scorer signing authority, invented payment, altered amount, rehashed false production approval, rehashed charge permission and an unrehashened value mutation. All are software controls, not real-life attacks.

## Value of the synergy

An assurance service can use source changes to invalidate affected policy claims; use GSPC to run measurable controls and guardrails; refuse inaccurate aggregate scores before signing; bind exact source, policy and evaluator versions to an existing Council-signed Merkle capsule; distribute the verified signed result to an external receiver with separate acceptance; and optionally charge for a fresh artefact only after x402 payment settlement and deliverable-byte matching. This is a falsifiable proposed system, not a claim that the full chain is operating today.

A signature or x402 challenge is never sufficient to establish model safety or regulatory compliance. Each stage has a different trust boundary and a different human/technical owner.

## Unclosed operational gates

1. Scoped, genuine security owner and consented lab, with at least one real reviewed advisory-to-system exposure mapping and five NOT_UPDATED adapters either refreshed or held.
2. Actual NeMo/TrustyAI or infrastructure policy check on a pinned model with independent before/after tool-effect witness; mock tests do not qualify.
3. Real GSPC model/agent-control experiment with independently labelled controls, preregistered metrics, false-positive/negative rates and source-score-integrity gate.
4. Production issuer uses existing Council keys, canonical capsule IDs, Merkle inclusion, signature and correction ancestry; separate independent receiver replays same bytes.
5. Explicitly authorised real x402 payment/settlement, byte-bound receipt and human/recipient acknowledgement; HTTP 402 only means a quote.
6. Named independent experiment reviewer, scientific claims approval, privacy/source rights, documented hardware/latency/cost; no standards or commercial endorsement inferred.

M4 free space on the previous inspection was below the existing 5 GiB floor, so no heavy model activation. No extra scheduler or parallel root ceremony was created.

## Reproduce

python3.11 tools/assurance_chain_readiness.py --output /tmp/assurance-readiness.json

python3.11 -m unittest discover -s tests -p test_assurance_chain_readiness.py -v

Read version-controlled receipt: reports/2026-12-01-assurance-chain-readiness.json. Every input and component is pinned by exact SHA-256; the composite output is a locally hashed record and NOT a Council-signed evidence capsule.

## Related source records

- docs/THR01_PUBLIC_SOURCE_EVIDENCE_REPORT.md — real CISA/Council/x402 metadata.
- docs/SCORE_GATE_01_RESEARCH_REPORT.md — actual GSPC raw denominator defect and fix.
- docs/X402_GATE_01_CHALLENGE_PARITY_REPORT.md — actual x402 HTTP 402 offer semantic checks.
- docs/COUNCIL_SEPARATION_RAILS.md — NeMo and TrustyAI adapter contract.
- Red Hat Research: https://research.redhat.com/blog/article/documentation-is-not-assurance-five-tests-for-ai-governance-that-works/
- Microsoft real-world cloud credential abuse: https://www.microsoft.com/en-us/security/blog/2026/11/05/threat-actors-use-agentic-ai-tooling-to-find-and-abuse-exposed-secrets/

This report is a reproducible engineering experiment preprint; external peer review and all production gates remain open.
