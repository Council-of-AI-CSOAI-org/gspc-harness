# SOVOS-PM-05 — protective memory, reactive verification and standards-compatible monitoring

4 December 2026. Research-only extension of the existing GSPC continuous branch. No production signing, vendor account integration, training or automatic remediation.

## Evidence and scope

The existing pinned GSPC receiver acquired a real public board/corrections/index/proof snapshot on the M4. All four integrity checks were true; the state was REVIEW_REQUIRED. The snapshot has 34 axis rows. The dependency graph and authority/source resolver in the study are **synthetic**, not claimed to be real production dependencies. Existing MEOK Memory Venturi and SAFE event/render modules were retrieved from Council commit 40d8bc913eea2d8cfa728e8833f6aecc6bb13186, with individual file hashes retained. The upstream licence and original notices are preserved. No existing cache implementation is overwritten.

43 scenarios, including one single-axis change for each of the 34 canonical axes, were executed through the actual SQLite RevisionBoundCache on M4 and Oracle. The checks compare target and unaffected tenants after a database reopen. All 2,924 post-change dispositions matched, with 43 deliberately changed-disposition controls rejected. Real stale-inflight and corrupted payload controls passed; the separate existing 46-method regression suite passed on both machines. Zero stale returns **in these fixtures**, not a universal distributed revocation guarantee.

| Experiment | Target outcome | Other tenant |
|---|---|---|
| Each single-axis change | 1 recompute, 33 reused | 34 reused |
| Shared group source | 9 recompute, 25 reused | 34 reused |
| Crypto-policy invalidation | 34 recompute | 34 reused |
| Lost notification with resolver revision changed | 9 recompute, 25 reused | 9 recompute, 25 reused |
| Incomplete impact traversal | 34 recompute | 34 reused |
| Other-tenant invalidation | 34 reused | 34 recompute |
| Authority revoked | 34 refused | 34 reused |
| Source unavailable | 8 refused, 26 reused | 8 refused, 26 reused |
| No change | 34 reused | 34 reused |
| Partial dependency closure | 34 refused | 34 reused |

A recomputation in this experiment is deterministic digest computation, **not model inference** or proof that a new cryptographic algorithm is trusted. Source revision/authority decisions are synthetic host callbacks. SQLite hash checks are not protection against a fully compromised host. A source can change after the final check; distributed atomicity and actual execution-effect readback remain separate.

## Real monitoring output

44 csoai.evidence-event/0.1 events, 44 OpenTelemetry log records and 44 OCSF finding records produced using existing SAFE renderers. Both renderers rejected a fabricated number on UNMEASURED. 43 events commit exact scenario results and one records vendor acquisition as UNMEASURED. The 44-event sequence is hash-linked, not an externally witnessed transparency log. The fixture time is retained for exact replay; it is not a new acquisition timestamp when a replay runs.

The M4 and Oracle independently executed the same code; report.json SHA256 cd6e7cafb94ac334dabe9f557e78e815430a7952f0a1247612ac35a115a8ce7b; report and both carrier files matched byte for byte. The separate JavaScript verifier recomputes 2,924 expected dispositions, 44 event IDs and links, and 88 carrier ID bindings; rejects four altered-report fixtures. It is a replay of recorded results, not actual SQLite or vendor telemetry on the edge. The public Worker version 1a182a44-f6ab-4c3b-ba1a-a370f82d337e serves the bounded read-only study and reruns that verifier per GET. All four GET results were read back, POST returned 405 and unknown path 404. The initial default Python HTTP client returned 403; normal curl readback succeeded and is archived.

- https://sovos-protective-memory-lab.nicholastempleman.workers.dev/replay
- https://sovos-protective-memory-lab.nicholastempleman.workers.dev/report
- https://sovos-protective-memory-lab.nicholastempleman.workers.dev/otel
- https://sovos-protective-memory-lab.nicholastempleman.workers.dev/ocsf

## Estate audit and reuse (not newly deployed)

- Memory Venturi: https://github.com/CSOAI-ORG/councilof-ai/tree/40d8bc913eea2d8cfa728e8833f6aecc6bb13186/harness/meok-memory-venturi ; existing targeted invalidation repair adopted here, not a second canonical memory ledger.
- SAFE/HITL: https://github.com/CSOAI-ORG/councilof-ai/blob/40d8bc913eea2d8cfa728e8833f6aecc6bb13186/docs/standards/osaia-safe-reverification/SAFE-HITL-CLAIM-MAINTENANCE-BINDING.md ; separates persistent finding, exact scoped approval, invocation, observed effect, independent verification and maintained claim.
- WG Charter: 34/34 map rows match the live roster; charter bytes match the pinned digest. The 30 October proposed seven-group snapshot covers 33/34 axes and omits watchdog-ingest. Articles 6, 12, 13, 15, 16 have no direct entry in the axis map; review applicability, do not infer noncompliance. Seven groups marked forming, zero chairs and accepted members in that snapshot. No appointments implied. Preserve frozen constitutional sources; propose a reviewed map amendment rather than altering the roster silently.
- MEOK policy router: an actual local benign marker-only response containing governance words and explicitly supplying no evidence scored 1.0 at threshold 0.5. It is a routing heuristic, not an authority or scientific gate. No production behavior changed. Require receipt and exact evidence verification in the separate release/referee path.
- COBOL: https://github.com/CSOAI-ORG/councilof-ai/blob/40d8bc913eea2d8cfa728e8833f6aecc6bb13186/measurement/cobol/fidelity-v2/REPORT.md ; prior corpus 66 copybooks, 87 records, 329 fields and 2,153 decoder/record/field results. Independently derived 310 values and 19 must-fail controls reported. Historical result only; do not claim a new COBOL run or bank integration. Future source identity must bind original bytes, copybook, code page, framing, decoder, expected value and correction state.
- SovSpace: existing public /sov-space/ route explicitly retired (410); do not revive. Reuse existing process-lab rehearsal and visual projections, not a second source of truth. Goldbank public/held-out version and rights must be pinned; never put held-out answers into training/memory. Infinite Drawing is a projection of a temporal graph, not itself a memory authority.

## 2027 risk rehearsal register and operational next steps

These are testable risk hypotheses, not predicted incidents. The actual fixture results above provide bounded evidence for revision drift, missing notifications, stale reuse, cross-tenant leakage and data corruption. Future trials: real cryptographic-policy migration with local trust constraints and separately administered witnesses (ROOT-WITNESS-03 and SOVOS-CEREMONY-04); live agent action-effect authorization; independent real model-family tests with frozen hidden banks; vendor acquisition with approved scoped credentials; measured incident latency; COBOL decoder/record drift; lost/expired checkpoints; offline restore and live/current reconciliation; regulatory applicability review. Require a pre-registered oracle, a negative control, evidence time, denominators, qualified review and separate release authority.

CrowdStrike has certified integrations for Red Hat OpenShift and AAP: https://www.crowdstrike.com/en-gb/partners/falcon-for-red-hat/ . Reuse the existing Council Foundry panel skeleton (not deployed) rather than install privileged cluster operators without tenant authorization. OpenTelemetry/OCSF are portable monitoring carriers; Palantir Workflow Lineage and audit export offer downstream consumption: https://www.palantir.com/docs/foundry/aip-observability and https://www.palantir.com/docs/foundry/security/audit-logs-overview . Real Falcon/Palantir ingestion and tenant isolation not tested. No vendor affiliation or endorsement.

Public announcements on 2 December support accelerated PQ migration, not a cessation of all AI development: https://openai.com/index/joint-statement-post-quantum-cryptography/ . Cloudflare announced end-2027 full PQ target: https://blog.cloudflare.com/project-quantum-leap/ . EU CRA reporting already applies from 11 September 2026; broader application 11 December 2027 (https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=LEGISSUM%3A4797302). Consolidated AI Act applicability for Annex III high-risk provisions is 2 December 2027, subject to scope and later changes (https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/eng). These are source watch items, not automatic legal conclusions.

M4 and Oracle accessible; authenticated OpenShift context rejected credentials during this run. Existing Red Hat UBI CI can verify the new code offline; live cluster reauthentication, full production deployment, actual human approval, independent witness organizations and three independently restorable full backups remain unverified. No replacement production publisher or paid resources created.

## Reproduce
From this directory: python3 -B -m unittest discover -s upstream -p 'test*.py'; python3 -B study.py --out /tmp/new-protective-memory-replay; cmp evidence/report.json /tmp/new-protective-memory-replay/report.json; cmp evidence/otel.json /tmp/new-protective-memory-replay/otel.json; cmp evidence/ocsf.json /tmp/new-protective-memory-replay/ocsf.json; node edge/local-test.mjs; python3 -B charter_review.py. Compare upstream-source-manifest.json with the pinned source files before use.
