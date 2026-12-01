# When security facts change, why doesn't the evidence follow?

**Council of AI research note | 1 December 2026 | Exploratory, source-backed observation**

Cloud attacks can move faster than processes used to maintain evidence. Microsoft Security Research's 5 November 2026 report described agent-assisted abuse of exposed secrets, including a case progressing from public-code credential discovery to Azure Key Vault exfiltration in roughly five minutes. Its September Storm-3168 investigation documented compromised cloud service principals used for destructive and credential operations. These are incidents reported by Microsoft, not attacks reproduced by Council.

Red Hat's July 2026 benchmark showed how application-level egress controls and VM isolation stopped different classes of failure. Its Fall 2026 governance research raised an equally consequential question: after a model or control has been tested, who maintains the conclusion and can verify that it remains valid?

## What we actually measured

We retrieved the CISA KEV catalogue at two immutable commits, 30 October and 27 November 2026, alongside the Council's publicly served capsule index, x402 catalogue and external-use feed. The catalogue increased from **1,766 to 1,808 entries**, with **42 additions, 76 changed existing records and zero removals**. Of the 76 edited entries, two changed their required-action text; other fields included descriptions, product names and vendors. A changed advisory is not necessarily a new legal obligation or evidence that an organisation is affected.

The public Council capsule index is internally count-consistent: **10,629 capsules across 12 batches**. Yet it also declares **five daily adapters NOT_UPDATED**. The public x402 catalogue has **130 records**, of which 89 are labelled DELIVERED, 14 REFUSED, 1 MISMATCH and 26 UNMEASURED. These catalogue values do **not** establish completed paid transactions, delivery to named recipients or independent acceptance. The public external-use feed contains eight owner-reviewed events, not an adoption census.

This raises a concrete interoperability problem: **historically signed evidence is not the same as continuously maintained evidence that reacts when external sources change**.

## The proposed solution

A source revision should trigger a scoped dependency check. A qualified reviewer identifies applicable policies and affected controls; a real check is executed; the existing Council issuer binds the result to the exact source and policy versions; an independent recipient verifies the resulting signed capsule. When any component changes, a new, traceable correction supersedes the previous claim. x402 can fund an on-demand refresh, but payment and recipient-acceptance evidence must be independent from the measurement itself.

This is a testable architecture, **not a claim that Council stopped a real breach**.

Our THR-01 implementation now parses exact source snapshots, creates a limited GSPC-style provenance/freshness measurement candidate, and tests refusals for malformed evidence, false approvals and payment claims. A separate synthetic CVE-to-control mapping fixture demonstrates a REVIEW_REQUIRED state. It does not touch live cloud credentials, scan third-party systems or issue a production signature.

The next decisive study is a real, externally replayed correction roundtrip: source change → reviewer-approved mapping → policy execution → existing Council signature and inclusion proof → independent receiver acceptance → actual correction notification, and separately an authorised paid result if x402 is used. Preregister latency, missing-data rates, false holds, cost, failure and rollback controls. Publish adverse and null outcomes.

**Sources:** CISA https://github.com/cisagov/kev-data ; Microsoft September https://www.microsoft.com/en-us/security/blog/2026/09/25/storm-3168-agentic-driven-cloud-attacks-using-compromised-service-principals/ ; Microsoft November https://www.microsoft.com/en-us/security/blog/2026/11/05/threat-actors-use-agentic-ai-tooling-to-find-and-abuse-exposed-secrets/ ; Red Hat sandbox benchmark https://developers.redhat.com/articles/2026/07/23/why-your-ai-agent-needs-two-sandboxes-benchmark-data ; Red Hat governance analysis https://research.redhat.com/blog/article/documentation-is-not-assurance-five-tests-for-ai-governance-that-works/ . Full reproducible measurements, hashes, test coverage and limitations appear in THR01_PUBLIC_SOURCE_EVIDENCE_REPORT.md.
