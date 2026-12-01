# PDF-01 — From one changed PDF to a governed evidence hold

Council for the Safety of Artificial Intelligence | Research preprint | 1 December 2026
Evidence classification: EXECUTED SYNTHETIC FILE AND CRYPTOGRAPHIC SOFTWARE EXPERIMENT. Not an observed breach, real model safety evaluation, real human vote, production control or signed Council capsule.

## Research problem

Can a single altered PDF or CSV record be detected and its downstream measurement, training, claims, correction and x402 dependencies held without disabling unrelated autonomous work? Can a WG-style approval boundary ensure a simulated consensus is never misrepresented as actual human authorisation or a root ceremony?

The motivation is that a file's name, size, page count and even a signed downstream report can remain plausible when the underlying data has changed. A cryptographic signature proves committed bytes, not underlying truth. Council needs source-version trust, causal dependency scope, raw-score integrity, qualified human review, independent witnessed execution and append-only corrections before signing or selling fresh evidence.

## Predeclared controls and methods

Fixture generator: tools/doc_corruption_fixture.py. All input data fictional; NOT Synthea or real medical/legislative records. The input includes a valid PDF with the exact visible text Synthetic policy: ALLOW, a two-row synthetic CSV, a JSON test charter, a separately pinned original manifest SHA-256, a dependency graph, and a Croissant-like v1.1 JSON-LD resource descriptor with W3C PROV-O-style derivation references. The descriptor is only checked against local FileObject paths, MIME types and SHA-256; formal MLCommons conformance remains NOT_RUN.

The mutated PDF says Synthetic policy: BLOCK. Both PDFs are genuine one-page, parseable, 598-byte files. Their SHA-256 values differ:
- original: b4aa86f3885f8f6318cdbcc35dc6d3d0ddcda686a7f2653c5b0c9c2ca88339b4
- changed: 31127383d5d5d44459dcd1c3c9e3c150e4ab2c01bbfdcb2543bd80b79d3407b9

The dependency graph has branches from files to dataset sources, simulated training embeddings, two GSPC candidate measurements, claims, prospective capsules and distinct x402 packages. An independently pinned baseline is mandatory: if data and its mutable manifest are changed together without a trusted external baseline, integrity alone cannot identify the compromise.

## Actual experimental results

| Case | Changed files | Held descendant nodes | Unaffected descendants |
| --- | ---: | ---: | ---: |
| Unchanged control | 0 | 0 | 10 |
| One same-size PDF changed | 1 | 5 | 5 |
| One CSV row changed | 1 | 5 | 5 |
| Shared charter edition changed | 1 | 10 | 0 |
| PDF removed | 1 | 5 | 5 |
| Previously undeclared file added | 1 | 10 | 0 |
| PDF and CSV changed | 2 | 10 | 0 |

Results: 6/6 curated changed-source scenarios were held and 0/1 unchanged scenarios was falsely held. No population-level detection performance, confidence interval or security efficacy is claimed because this is a seven-case hand-designed fixture.

A separate in-memory reference executor simulated six harmless actions: the unchecked control executed two policy actions after the PDF changed; the gate-using control executed zero affected actions after the change, while two unaffected patient-lane actions proceeded. This is ACTUAL simulation code executing decisions, not proof that MEOK or any external agent was stopped. A reference executor can only block actions it actually intercepts.

## Human and charter gates

The review request is bound to an exact observation SHA-256, charter version hash, requested action, proposer and expiry. Two distinct test actors in the domain_reviewer and safety_reviewer roles signed the same request with real Ed25519 algorithms. Tests rejected expired, forged, changed, duplicate-role, proposer-self-approval and duplicate-person votes. The deterministic fixture keys are deliberately known; they prove cryptographic software behaviour only. The result explicitly says PASS_TEST_SIGNATURE_QUORUM_ONLY and human_approval=NOT_OBTAINED.

A four-event correction-candidate ledger recorded DETECTED, REVIEW_REQUESTED, TEST_SIGNATURES_VERIFIED and CORRECTION_PROPOSED, with immutable predecessor hashes. A replacement or restored source can be remeasured, but publication remains held even after the bytes match again. Real Council identity federation, signatory role registry, key custody, independently accepted correction and root ceremony are NOT IMPLEMENTED in this study.

The actual CouncilOS internal HIVE-HARMONY charter requires a single lane/writer, honest states, byte-based adjudication and escalation for owner rulings. These internal governance rights are distinct from W3C community-group participation. The existing Council root ceremony must come AFTER the applicable human authority, source and scientific review; a test-signature quorum is not a ceremony.

## 34-axis interoperability crosswalk

A real read-only HTTP GET of Council's public GSPC API returned 34 axis records (175,806 bytes). The exact source digest, acquisition timestamp and snapshot are archived. The study created a separate 34-row coverage manifest: 18 suggested axis follow-ups, 16 outside this fixture, and **zero newly measured axes**. Possible targets include governance, safety, provenance, conformance, continuity, measurer-integrity, detector interoperability, harness fidelity, regulator transparency, claim maintenance and watchdog intake.

Do not turn the board's existing MEASURED statuses into a claim this experiment reran those axes. Every actual measurement capsule needs a scoped coverage statement; not every regulation or axis is universally applicable. Unsupported jurisdiction/article applicability must remain NOT_APPLICABLE, UNMEASURED or HOLD with a cited edition, never a default compliant label.

## A real historical claim-maintenance conflict found

The dated 25 August 2026 CouncilOS methodology says unparseable model output is counted incorrect, whereas the newer GSPC contract treats such results as UNMEASURED. A 1 December Inspect AI experiment proved the denominator problem can lead to an erroneous SUCCESS aggregate. Owner adjudication is requested at https://github.com/Council-of-AI-CSOAI-org/council-os/issues/3. Preserve both documents and actual prior signed outputs pending a scoped correction; do not silently overwrite the root.

## The operating sequence and open gates

(1) Autonomous monitor observes source bytes, policy editions, Croissant metadata, runtime and claim changes; keep unaffected, previously authorised work running.
(2) GSPC and Reaction measure relevant cases; stop/quarantine affected training and issuance. The actual enrolled executor must enforce a denial at a checkpoint; a decision log cannot physically stop arbitrary agents.
(3) Qualified humans review factual corrections, law/source applicability, thresholds, privacy, consent, conflicts and new authority. A policy can preapprove low-risk automatic work; high-risk interventions need actual scoped signoff.
(4) Claim Maintenance issues an append-only correction proposal. A real independent remeasurement and source-score preflight verifies the corrected input and outcome.
(5) Only after applicable approvals does the existing Council root owner sign/anchor a successor and publish the correction, with Merkle inclusion and independent receiver replay.
(6) Verified delivery and recipient correction acknowledgement are distinct from signed record creation. Optional x402 payment requires an actual challenge, authorised settlement and delivered-byte match; no grade or certification is purchased.
(7) Return to monitoring and invalidate stale evidence when source editions or controlling rules change. Automated retraining needs separate dataset rights, validated model evaluation and release approval.

At this study's cut-off: actual human approval NOT_OBTAINED; real MEOK effect enforcement NOT_INSTALLED; Council root ceremony NOT_RUN; independent outside receiver NOT_OBSERVED; live paid x402 NOT_ATTEMPTED; universal global regulatory compliance NOT_ESTABLISHED.

## Reproduce and inspect

- PDF, CSV and source manifest: evidence/single-file-charter-20261201/
- Tools: document_lineage_gate.py, doc_corruption_fixture.py, wg_human_correction_gate.py, reference_executor_pause.py, axis_scope_receipt.py, run_document_corruption_study.py
- Full raw study receipt: evidence/single-file-charter-20261201/experiment_report.json
- Source 34-axis receipt: evidence/single-file-charter-20261201/axis_scope_receipt.json
- Unit tests: tests/test_single_document_hitl_gate.py and tests/test_document_study_archives.py

Reproduction command: python3.11 tools/run_document_corruption_study.py --output-dir evidence/single-file-charter-20261201 . Source checks should be run with pypdf 6.12.2, cryptography 46.0.7, and the existing Inspect AI environment. Work products are local records and are not equivalent to a signed Council or SCITT issuance.

## Primary research and standards context

MLCommons Croissant 1.1: https://docs.mlcommons.org/croissant/docs/croissant-spec-1.1.html
W3C PROV-O: https://www.w3.org/TR/prov-o/
MITRE Synthea: https://github.com/synthetichealth/synthea
OWASP document prompt injection guidance: https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html
Red Hat Research, Documentation is not assurance: https://research.redhat.com/blog/article/documentation-is-not-assurance-five-tests-for-ai-governance-that-works/
Earlier Council GSPC report: docs/SCORE_GATE_01_RESEARCH_REPORT.md
Earlier Council cross-system evidence: docs/EMERG_01_ASSURANCE_CHAIN_READINESS.md

**Publication limitation:** This is a reproducible controlled research preprint, not an external peer-reviewed white paper, clinical assessment, blanket regulatory conformity certificate or deployed security system.
