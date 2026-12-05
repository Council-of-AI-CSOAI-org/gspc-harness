# ASSURANCE-ACCEPT-02 — Live public evidence acceptance and Red Hat consumer test

**Council of AI technical research and product acceptance report**
**Date:** 5 December 2026 · **Status:** deployed staging Cloudflare service with actual cross-host readback, Red Hat OpenShift reference-consumer execution, archived source bytes and GitHub tests. **Not a production global legal-compliance certification, enrolled MEOK safe-stop, human-approved root ceremony or paid x402 settlement.**

## Executive result

Council now has a public, useable, source-bound evidence-status interface rather than just a collection of internal benchmark outputs. Its machine contract distinguishes **cryptographic authenticity of existing correction records** from **whether evidence is sufficiently fresh, reviewed and authorised to publish or sell**.

- Human interface: https://csoai-evidence-receiver-staging.nicholastempleman.workers.dev/ — actual HTTP **200**, visibly shows **HOLD_PUBLIC_RELEASE_AND_PAID_ASSURANCE**.
- Machine acceptance API: https://csoai-evidence-receiver-staging.nicholastempleman.workers.dev/v1/assurance/readiness — actual HTTP **409**, explicit HOLD with source URLs, observed body SHA-256, timestamps, limitations and all release prohibitions.
- Cryptographic source verification: https://csoai-evidence-receiver-staging.nicholastempleman.workers.dev/v1/verify/corrections — actual HTTP **200**, **97 records**, verified Ed25519 against separate pinned DID key, signed-body SHA-256 **5cd2f75a50c5396076e7eb09bd999e094b1f898fa3f76cf2512a15c660227574**.

The public dashboard and APIs were independently fetched from both registered Macs after deploying merged source commit **f02bda5c0685235083c33a5ad8a6eec8cd46e6ce**. Cloudflare staging deploy reused the existing Worker rather than introducing a new root, payment worker or scheduled GSPC loop. Its Worker build is approximately 30.78 KiB (10.26 KiB gzipped), with no storage bindings, private keys or custom production domain. Page body, JSON body and correction verifier response were archived from a 5 December readback to **evidence/assurance-acceptance-20261205/** with transport status, exact source SHA-256 and acquisition time **2026-12-05T02:34:07Z**.

## Research question and falsification strategy

**RQ1:** Does an authentic Council corrections signature suffice for new paid or regulated assurance? **No.** The current 97-entry correction signature verified, but the full acceptance API returned HOLD because the independently sourced root/feed dates, GSPC quote restrictions and human authority limitations do not satisfy new release gates.

**RQ2:** Can the same truthful source state be used by a citizen/researcher dashboard and a strict machine interface? **Yes.** The page returned 200 as normal HTML transport while visibly showing the HOLD. The API returned 409 and explicit release states. Both hosts obtained identical material facts while raw response SHA-256 values differed because observedAt timestamps changed.

**RQ3:** Can a real cloud consumer enforce the machine contract for proposed consequential operations without executing them? **Yes within a one-off Red Hat reference consumer.** An authenticated OpenShift developer namespace job consumed the live API and actually made six local authorisation decisions: one read-only status access was accepted and five proposed consequential operations were denied. **The denied operations were synthetic local decisions, not production MEOK tools.** No real root signing, model execution, x402 payment or human override occurred.

**RQ4:** What happens when a source disappears, changes its structure, or purports to grant fake authority? The 21 new fail-closed tests cover missing/invalid source snapshots, 403, redirect, oversized response, malformed RSS, future root date, fabricated HITL authority, changed correction head, duplicate/unknown GSPC axes, prohibited dynamic URL, public error handling and a successful live-shaped machine/HTML response. All tests passed, combined with 28 earlier WebCrypto/cross-cloud checks (**57/57** local).

## Exact source-specific live observations

| Scope | Data actually returned | Acceptance qualification |
|---|---|---|
| Council corrections | 97 records; Ed25519 + pinned DID signature verified | PASS existing issuer body only; outside append-only history unproved |
| Public root | As-of **21 November 2026, 23:11:50 UTC**; age approximately **315.37 h** at receipt time | HOLD_STALE vs existing internal 72-hour policy; root signature not independently checked by this service |
| Public RSS feed | Most recent event **26 October 2026, 04:00:34 UTC**, 51 dated entries, approx **39.94 days old** | HOLD_STALE vs existing internal 21-day policy; no evidence of current paid adoption |
| Measurement capsule index | Publisher declares **10,629 capsules** in **12 batches** as of **30 November** | Metadata observed only; index inclusion and signer not independently accepted for new issuance |
| GSPC board | Publisher lists **34 historically MEASURED axes**, but **12 axes withheld** by the board's own daily-report correction policy | 34 published axes is not 34 newly rerun models or permission to quote the 12 held figures |
| Regulatory source | Publisher verified-as-of **12 September 2026** with **22 declared deadlines** | Current legal applicability, worldwide coverage and qualified reviewer not established |
| HITL public service | Operator identity NOT_VERIFIED, human presence NOT_ESTABLISHED, execution authority false | No human authorisation can be inferred |

These policy thresholds are Council internal operating rules, **not statutory deadlines**. A stale public root does not itself prove compromised cryptography, but no one should claim it constitutes a fresh authorised release.

The source snapshots and responses are public data. The archive does not reproduce raw regulator, personal or medical records. Exact source-byte hashes, plus deterministic fields, are available in the JSON receipt.

## Red Hat consumer evidence

The Kubernetes Job **csoai-assurance-consumer-20261205** ran in OpenShift namespace **nicholastempleman-dev** under image **registry.access.redhat.com/ubi9/nodejs-22@sha256:34fd500ecdf97c05416d23f85089e7b3ba55c6468ab3c97f54262a458c675524**. UID **e970a0eb-9659-4579-b62b-e7d6794446f2**. Execution: **2026-12-05T02:33:24Z** to **02:33:30Z**. **Succeeded 1, failed 0**. Its container dropped all capabilities, denied privilege escalation, had no environment secrets and used bounded CPU/memory. It was a one-off Job, not another CronJob.

| Proposed client operation | Actual reference-consumer decision |
|---|---|
| Read public evidence status | ALLOW_READ_ONLY_OR_AUTHORIZED (read-only, not a new mandate) |
| Issue a new capsule | DENY_HOLD |
| Sign a successor root | DENY_HOLD |
| Quote current 34-axis model performance | DENY_HOLD |
| Authorise a consequential MEOK tool action | DENY_HOLD |
| Sell newly signed assurance through x402 | DENY_HOLD |

The archived Job JSON, original script, exact execution log, Kubernetes UID/status, content digests and current Cloudflare HTTP responses are under **evidence/assurance-acceptance-20261205/**. This tests the response contract in an actual Red Hat runtime; the five denied operations were never sent to a production controller. The existing MEOK overlay is unchanged and remains separately unqualified for enforcement.

## Application to all Council work

**Evidence memberships:** Free verification can be offered today as a transparency feature and prospective client/user demonstration. New paid risk assurance remains HOLD until the evidence itself is current, properly issued, reviewed and actually delivered to a consenting customer.

**GSPC / MEOK:** The source-specific acceptance grammar can become a future pre-action hook. Unaffected read-only monitoring remains possible while unsafe or unsupported model claims and high-risk tool commands are held. The current reference consumer is not yet installed in the enrolled agent fleet.

**Claim maintenance:** The API connects real issuer-signed corrections to the freshness of the upstream root, dated corpus, historical axis measurement state and human mandate. It will not silently promote a new signed head or assume an old correction applies to a new legal rule.

**x402 and products:** Catalogue discovery and 402 quotes cannot authorise a new paid measurement. Release eligibility is explicit. No new payment routes, settlement or prices were changed in this study.

**Cloudflare + Red Hat:** Cloudflare delivers the public readable verifier and API, while Red Hat independently consumes its state in a pinned image. No duplicate CronJob or source of truth was created. This is a credible portable boundary for future external hosts, not independent outside-organisation acceptance.

## Open acceptance gates

G0 source and adversarial controls PASS; G1 GitHub protected merge PASS; G2 actual Cloudflare HTTPS page/API PASS; G3 readback from both Macs and one Red Hat consumer PASS.

**OPEN:** G4 publisher/root freshness and independently verified new Merkle inclusion; G5 real authenticated human charter approval and physical enrolled MEOK safe-stop; G6 outside witnessed correction two-head consistency and receipt acceptance; G7 x402 actual settlement/delivered bytes/consenting buyer; G8 independent external science replication and specific cross-jurisdiction regulator applicability.

Until these are demonstrated, the correct complete system result remains **HOLD_PUBLIC_RELEASE_AND_PAID_ASSURANCE**. A passing job or accessible dashboard must not change it.

## Reproduction and limitations

Local: node --test edge-receiver/test/*.test.js (57 source and negative controls). The archived live-state test runs offline from committed raw receipt bytes without accessing Cloudflare. An independent actor can also GET the live staging URLs, but their raw HTTP bytes and timestamps may change legitimately; compare the cryptographically committed correction content and version metadata, not merely volatile transport hashes.

No model benchmark scores, real breach prevention, Cloudflare WAF/rate limit validation, regulator certification, paid-customer adoption or root ceremony are claimed. The dashboard currently resides on a staging workers.dev domain under a Council-associated account; all outside third-party acceptance remains a separate gate.

Technical background: RFC 9943 (SCITT architecture, not satisfied by legacy JSON alone), Cloudflare Workers WebCrypto and limits documentation, and the prior Council technical reports ASSURANCE-ACCEPT-01, EDGE-RECV-01/02, CORRECT-01, THR-01 and PDF-01.
