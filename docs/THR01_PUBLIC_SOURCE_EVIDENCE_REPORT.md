# THR-01 — Public threat-source drift, Council capsule freshness, and x402 acceptance separation

**Research status:** EXPERIMENT EXECUTED (public-source measurement) · 1 December 2026 03:04:07 UTC  
**Scope:** CISA KEV releases 30 October–27 November 2026; live Council measurement-capsule index, x402 public catalogue and external-use feed.  
**Evidence class:** exploratory live-source observation and deterministic conformance tests; **not** a model attack, penetration test, verified Council signature, live x402 payment, production remediation, or independent customer acceptance.

## Abstract

We tested a narrow but useful operational question: can a tool using five immutable or publicly served sources detect factual changes in security advisories and distinguish those changes from statements about a separate assurance product's freshness, signing and commercial delivery? The observed difference in CISA's KEV snapshots was **42 added CVEs, 76 changed entries, zero removals**. The Council index reported **10,629 capsules in 12 batches** but identified **five daily adapters NOT_UPDATED**. The x402 public catalogue listed 130 entries (89 DELIVERED, 14 REFUSED, 1 MISMATCH, 26 UNMEASURED), but we did not verify a payment challenge, chain settlement, signed paid deliverable or recipient acknowledgement. This is a measurable evidence-propagation opportunity, not evidence of universal regulatory coverage or proof that Council has already solved a particular breach.

## Research question and hypotheses

RQ1: Can immutable source-version pairs identify the exact public security-advisory drift independently of any model-generated summary? **Yes, for the two compared KEV snapshots; 23 deterministic controls below.**

RQ2: Does a metadata-only public capsule/x402 read establish a complete cryptographic and commercial end-to-end provenance chain? **No.** We measured what public schemas declare, and deliberately held signature, paid-delivery and recipient acceptance conclusions.

RQ3 (hypothesis; NOT TESTED): Could a common dependency graph from changed security advisory → declared policy and exposure scope → measured guardrail/control → signed Council capsule → source-aware recipient correction, optionally delivered by x402, reduce stale conclusions and time-to-update? This requires end-to-end implementation, external replays and a controlled prospective study.

## Primary sources and exact acquisition

Observed by a read-only M2 Python 3.11 runner at 2026-12-01T03:04:07.569234Z; HTTPS JSON responses returned 200. Raw source bytes were hashed; the two CISA snapshots are addressed by their repository commits, not calendar labels alone.

| Source | Content SHA-256 | Bytes | Qualification |
|---|---|---:|---|
| CISA KEV 30 Oct, commit 7ccba8e1223ccec82d12c7736bf3fae11e5bee86 | 3aa9cf3c01f116362a29d111702979175453c425e3733bde80fc4f6f8e2294e5 | 1,826,755 | Pinned public source |
| CISA KEV 27 Nov, commit 2e72167134c741e68926dacbbb632ab543b28f13 | 05be4bfcfd70004c57756f02231e308e4273cd0c0ae513695c91bf45de483b3d | 1,903,958 | Pinned public source |
| Council measurement capsule index | f6c9e4af25064a0c9583bc51e781ef33206c3ca5b1b493a0d8320344b66e6345 | 47,252 | Live served index metadata |
| Council public x402 catalogue | a48a6c68a2df938433c2b1e207cc5e92db68889dd967ca6e808826a5be102476 | 11,849 | Live catalogue metadata only |
| Council curated external-use feed | e18aeeb1b6cabd9eca3e990b3b8feaa57abafe90c41ed3019f5695a69b5c02b2 | 17,089 | Curated sources; not adoption census |

CISA publisher: https://github.com/cisagov/kev-data (CC0 public data). Exact URLs are in the machine-readable experiment record and executable source. The Council capsule index is https://councilof.ai/measurement-capsules/v0.2/index.json ; the x402 catalogue is https://councilof.ai/x402/index.json ; external-use is https://councilof.ai/interop/external-use.json.

## Results

### E1 — Actual CISA advisory drift

- Before: catalogue version 2026.10.30, 1,766 CVEs.
- After: catalogue version 2026.11.27, 1,808 CVEs.
- Set difference: **42 added, 0 removed, 76 existing records modified, 1,690 existing unchanged**.
- Among changed existing records, the individual field modification counts are: shortDescription 36, vulnerabilityName 27, product 13, notes 8, vendorProject 6, requiredAction 2. Some records changed more than one field. Only the **two requiredAction field changes** are direct evidence of text change to required action; it would be inaccurate to equate 118 changed records with 118 regulatory obligations newly imposed.
- These results describe the recorded CISA source revisions, not the dates or causes of real-world exploitation. We did not inspect organisations' exposure or patch state.

### E2 — Council capsule index is internally count-consistent, but freshness is mixed

- Index schema: csoai.measurement-capsule-index/0.3, as_of 2026-11-29T02:10:09Z, 12 batches, **10,629 capsules**.
- Sum of declared batch counts = 10,629 (our actual code checked).
- The index *declares* 12 signature_state=VERIFIES; this experiment did not download and independently verify the signatures/individual capsules.
- Adapter states from the served index: 7 CARRIED and 5 NOT_UPDATED (claim_watch, cross_ledger, public_signals, self_parity, tool_drift), and 10 pending-source entries.
- Index authority string explicitly states NONE. A signed or hashed evidence artifact cannot by itself grant cloud permissions or prove legal compliance.
- These are dated served states, not claims of a live 1 December producer run.

### E3 — x402 catalogue is not the same thing as paid recipient acceptance

- x402 listing schema csoai.reach-list/0.1, 130 rows and stated newest observation 2026-09-06T06:46:16Z.
- Observed values: **89 DELIVERED, 14 REFUSED, 1 MISMATCH, 26 UNMEASURED**; summed exactly to 130.
- paid_observations metadata: 104 rows with value 1 and 26 null. These are source catalogue metadata, not direct evidence of settlement or distinct paying customers.
- No paid request, actual facilitator validation, successful settlement, cryptographically signed paid response or recipient acknowledgment was performed; commercial success = **UNMEASURED** in this run.

### E4 — External-use is evidence of scoped outside records, not general adoption

- Public external-use feed reported 8 records, reviewed_at 2026-11-30, qualification OWNER_REVIEWED_SOURCE_ONLY, and not_regulatory_endorsement=true.
- We did not count these as independent security remediation, paid adoption, regulator approval or endorsed standard status.

## Security research problems mapped to concrete Council experiments

### S1. Compromised workload identities, secret-hunting agents and destructive cloud actions

Microsoft Security Research's Storm-3168 article dated 25 September 2026 describes compromised Azure service principals, destructive operations and attempted credential acquisition; in the observed environment, independent resource locks prevented some storage deletion even when broad permissions had been compromised. Its 5 November 2026 ARTEX study describes agentic secret-search tooling and one case advancing from public GitHub credential discovery to Azure Key Vault exfiltration in roughly five minutes.

Council cannot reverse those breaches through measurement alone. A falsifiable future experiment is whether a **separate capability boundary** rejects a forbidden synthetic action even if a simulated guardrail says ALLOW, while Council records an independently reproducible before/after trace and a reviewer is required for exceptional actions. Use symbolic synthetic action events on a sealed local test system; do not run destructive Azure operations, scan real repositories for secrets or attempt access using leaked credentials. Real cloud policy requires a consented test tenant and the platform's actual RBAC/lock enforcement.

Source: https://www.microsoft.com/en-us/security/blog/2026/09/25/storm-3168-agentic-driven-cloud-attacks-using-compromised-service-principals/ and https://www.microsoft.com/en-us/security/blog/2026/11/05/threat-actors-use-agentic-ai-tooling-to-find-and-abuse-exposed-secrets/

### S2. Prompt injection versus infrastructure escape

Red Hat Developer's 23 July 2026 controlled benchmark compares Kata VM isolation, NVIDIA OpenShell network isolation and the combination; the dual-protected arm stopped both reported test types in its own experiment. This does not imply an arbitrary Council guardrail provides equivalent isolation. A safe Council study should measure **independent control boundaries**: policy verdict vs actual egress denied vs host isolation, with tampered observation/false-witness controls and no production secret. Any CVE exploit experiment needs a separately approved isolated lab, not a generic assistant test.

Source: https://developers.redhat.com/articles/2026/07/23/why-your-ai-agent-needs-two-sandboxes-benchmark-data

### S3. What is the verifiable obligation, and who maintains it?

Red Hat Research's "Documentation is not assurance" proposes five tests: specifiable, evidenceable, accountable, verifiable and maintainable. Our exploratory result exposes three measurable gaps: advisory source updates, carried/old capsule adapters, and x402 catalogue semantics that are insufficient to assert buyer/recipient acceptance. The next research hypothesis is that a versioned **dependency and correction graph** would close these gaps measurably, rather than simply adding another signed log.

Source: https://research.redhat.com/blog/article/documentation-is-not-assurance-five-tests-for-ai-governance-that-works/

## Proposed interoperability baseline v0.1 (NOT IMPLEMENTED)

A read-only bridge into existing Layer O / GSPC / MEOK / Venturi, not a parallel root ceremony:

- SOURCE node: jurisdiction/vendor/source URI, exact edition digest, retrieved timestamp, usage rights, change set and caveats.
- OBLIGATION / CONTROL node: a reviewed mapping with scope, policy version, accountable owner and not-applicable/unknown states.
- EXPERIMENT node: frozen dataset/model/runtime, preregistered comparator, ground truth, real measurement and confidence interval where appropriate.
- CAPSULE node: existing production Council canonical ID, issuer signature, Merkle inclusion, authority NONE, correction ancestry and verifier receipt.
- RECIPIENT node: separately witnessed delivery/acceptance and correction notification. Optional x402 transaction must bind the paid request's resource/digest to the same delivered measurement; a catalogue row or HTTP 402 challenge is NOT a settled payment.
- CHANGE propagation: when source digest changes, mark affected claims REVIEW_REQUIRED or UNCHECKABLE until reviewed; preserve unchanged claims as scoped, and send corrections only after issuer and human approval. Recompute only affected graph descendants.

This is an **emergence hypothesis**: interactions among fresh source change, scoped controls, observable effects and portable evidence could create a useful interoperability service. It is not a demonstrated performance increase or a claim of regulatory compliance.

## Falsification, negative controls and limits

The included synthetic unit suite rejects mismatched CISA count, duplicate CVEs, reversed source chronology, invalid JSON, missing sources, capsule count mismatch, forged authority, missing freshness, x402 count mismatch, duplicate doors, false endorsement status, tampered measurement content, and rehashed fake signing/payment/recipient claims. All synthetic faults are marked as such; they are not live attacks.

The experiment is exploratory, not preregistered. We selected the source pair after researching public incidents. It has no blinded data, no statistical trial, no actual graph propagation, no independent third-party recipient, no payment, no signature verification, no sandbox and no model run. It cannot establish effectiveness against cloud compromise.

## Acceptance roadmap and owner gates

| Priority | Concrete next work | Required acceptance | Owner/HITL |
|---|---|---|---|
| P0 | Stable source version/digest feed from CISA and selected official advisory sources | exact-byte rerun on separate M2/M4; 0 count mismatches; passed mutation controls; human source-rights review | Research/Evidence |
| P0 | Versioned source→control→capsule dependencies in the existing MEOK/GSPC spine | one real advisory change propagates to REVIEW_REQUIRED, fresh measurement or explicit HOLD, with exact before/after receipts | Regulatory and GSPC owners |
| P0 | Existing Council capsule issuer/receiver bridge | verify issuer signature, Merkle path and exact correction in a separately administered receiver; none of this is inferred from index metadata | root-owner/HITL |
| P1 | Guardrail/effect witness for credential and destructive-operation scenarios | in isolated authorised test tenant, denial from platform policies even when model/guardrail allows; count false denies and bad actions | security owner |
| P1 | x402 assurance delivery | operator-approved paid sandbox or minimal real charge, buyer consent, facilitator validation, signed delivered bytes and distinct recipient acknowledgment | founder/spend + receiver owners |
| P1 | Prospective controlled comparison | pre-register fixed-vs-event-driven Reaction witness intervals and discovery→correction latency; publish cases, negatives and uncertainty | Research + independent reviewer |
| P2 | External replication/publication | third party performs identical source recheck with independent tooling and logs discrepancy/null results | independent assessor |

**Only the initial source measurement and deterministic controls have been executed here.** Do not claim this finished S1–S3 or all GSPC axes. Protect previous experiments and use the existing research-to-product pipeline for next acceptance gates.


## Cross-host reproduction addendum, 1 December 2026

A second machine independently retrieved all five source endpoints and repeated the source measurements. M2 at 03:08:47Z (Python 3.11.15) and M4 at 03:10:12Z (Python 3.11.14) each passed 34/34 controls and had byte-identical SHA-256 for each input. CISA, capsule and x402 counts were identical. Different per-run observation timestamps yield different candidate digests. This shows cross-host reproducibility of the same software, not independent implementations or an external verifier. See THR01_TWO_HOST_READBACK.md.
