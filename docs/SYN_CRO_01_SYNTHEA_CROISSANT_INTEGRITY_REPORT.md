# SYN-CRO-01 — A genuine Synthea record mutation under Croissant 1.1 metadata

**Council of AI technical research, executed 1 December 2026**
**Evidence class:** authentic public MITRE Synthea-generated *synthetic* health-data bytes, formally validated Croissant 1.1 metadata, and controlled local integrity-failure experiment. No real patients, clinical judgement, AI model run, signed Council capsule, external human review or x402 settlement.

## Research question

A standards-valid dataset description is not proof that the actual source records have not changed. Can we use Croissant interoperability metadata plus a separately pinned source digest and GSPC dependency graph to detect and contain a one-byte clinical-code mutation in a real Synthea-generated CSV?

## Actual source provenance

Downloaded the official Synthea sample archive from https://synthetichealth.github.io/synthea-sample-data/downloads/latest/synthea_sample_data_csv_latest.zip through HTTPS. The acquired archive contained 8,986,435 bytes, SHA-256 **2d96d9ea4dc099f433e648d6403a8651b5c5362c8d706ac8aeffb98ed33b5426**. It is the public Synthea sample download; patients and medical records are synthetic, not real clinical records. Source URL and exact member metadata are recorded in evidence/synthea-croissant-20261201/source_acquisition.json.

We selected **conditions.csv** from the published archive: 579,074 bytes, 4,017 CSV records, columns START, STOP, PATIENT, ENCOUNTER, SYSTEM, CODE and DESCRIPTION, member SHA-256 **81afeb959d83666fab9509b3d14af7f11671c6929630d8e2d97d66e4d2c0517c**. The exact member bytes are preserved in deterministic gzip form (79,763 compressed bytes) so subsequent tests use immutable local evidence and do not need another public download. All sensitive-looking patient IDs are synthetic MITRE data; test outputs do not publish these values as real people.

## Methods and controlled intervention

1. Create a v1.1 Croissant JSON-LD descriptor with the official mlcroissant context, FileObject for conditions.csv, source SHA-256, data format, attribution, license, date and version. The official mlcroissant **1.1.1** validator accepted this revised descriptor with exit code zero and **no reported warnings**. The original PDF-01 descriptor had failed the same formal validator because its schema.org namespace was wrong; this is a new corrected descriptor, not a retroactive pass.
2. Parse all 4,017 original CSV rows. Change **only the first record's CODE** from 224295006 to 224295007, modifying exactly **one byte**, preserving UTF-8 CSV validity, column order, row count and total byte length. This is a laboratory corruption, not an actual Synthea file bug or clinically plausible diagnosis.
3. Validate the unchanged Croissant *metadata* while the mutated CSV is present; it still parses successfully. This is expected metadata-validator behaviour, not evidence of a Croissant security vulnerability. A valid description alone does not authenticate the underlying file.
4. Run the separately pinned Council manifest SHA-256 check, compare the observed CSV, and propagate a source change through a declared dependency graph from dataset to a hypothetical training input, GSPC provenance measurement, maintained claim, prospective capsule and x402 delivery.
5. Confirm false permission is not granted: no root ceremony, no human approval, no model retraining, no payment and no outside customer or clinical decision is inferred. Preserve these as explicit release HOLDs.

## Actual results

| Measurement | Observed |
| --- | --- |
| Original public Synthea conditions records | 4,017 |
| Original and mutated CSV file length | 579,074 bytes (unchanged) |
| Changed source bytes / records | **1 byte in 1 record** |
| Croissant 1.1 original metadata validation | **PASS** with official mlcroissant 1.1.1 |
| Same metadata parsed with modified underlying CSV | **PASS**, as metadata only |
| Council separately pinned source file digest | **MISMATCH DETECTED** |
| Downstream affected training / GSPC / claim / capsule / x402 nodes | **5 held** |
| Real clinical harm prevented, independently witnessed | **NOT MEASURED** |
| Real root, x402 payment and human approval | **NOT RUN** |

New one-byte-mutated source SHA-256: **2841e544c9cd681fc1cfcd755bbbc9f7d1973eddedf181522d3bcf755408625e**. The archived study receipt reports the same metrics and preserves the original source provenance.

The study has **11 source-bound tests**, including exact official member reconstitution from gzip, official Croissant metadata parsing, single-cell/single-byte mutation, unchanged dataset behaviour, source-file SHA parity, held downstream claim/delivery, forged baseline, forged FileObject digest, corrupt gzip archive and exact receipt reconstruction. This is a bounded conformance result; do not generalise 11 crafted controls to population-level error-detection rates.

## Implications for Council's ecosystem

Croissant solves a descriptive interoperability layer; Council's separate source-integrity and lineage gate contributes a *different*, complementary check. Synthea gives reusable fictional but domain-shaped inputs. GSPC scores a predeclared measurement, but source-score integrity must be checked before the existing Council issuer signs a result; Claim Maintenance preserves supersession; genuine charter/HITL approval and a witnessed executor effect are separate gates. x402 may deliver a newly calculated, independently checked artifact after an actual authorised payment, not certify that a dataset is clinically correct.

That separation gives a defensible research question for prospective external comparison: does combining Croissant resource metadata with independently pinned per-record/partition digests and human-reviewed correction chains reduce stale-source acceptance relative to metadata-only consumption, with what latency and false holds? A held-out independent multi-source dataset, consented humans and actual receiver must test it.

## Limits

- No Synthea Java generator run in this study; the source is the **official pre-generated Synthea sample**. This is authentic generated data, not a claim to have generated patients ourselves.
- Source ZIP origin is a recorded HTTPS acquisition and SHA-256, not a vendor-signed release attestation or independent provenance certificate.
- Formal Croissant metadata validation is separate from loading all records through the mlcroissant dataset API, which was not done.
- Source content can be false or biased before an original baseline is pinned. Hashes do not establish clinical truth or global statutory compliance.
- This did not test live EHR integration, confidential patient data, agent prompt injection, production model retraining, real MEOK safe-stop or a new signed Council capsule.

## Reproduction

Use Python 3.11, mlcroissant==1.1.1 in a local isolated virtual environment, the archived conditions.csv.gz and the repository tooling.

    mlcroissant validate --jsonld evidence/synthea-croissant-20261201/synthea_croissant_11.json
    python -m unittest discover -s tests -p 'test_synthea_croissant_integrity.py' -v

The original official 100-patient CSV archive need not be fetched again. Tests reconstruct the exact selected member source offline, mutate one cell deterministically, and compare Council's source-status and proposed claim/delivery holds. Formal dataset metadata validation and hash-integrity verification are both observable test gates.

## Primary references

- Official Synthea sample downloads: https://synthetichealth.github.io/downloads.html
- Synthea generator and licenses: https://github.com/synthetichealth/synthea
- MLCommons Croissant 1.1 format: https://docs.mlcommons.org/croissant/docs/croissant-spec-1.1.html
- Official validator: https://github.com/mlcommons/croissant
- Council prior single-PDF correction experiment: docs/PDF_01_CHARTER_CORRECTION_EXPERIMENT.md
- Council independently verified corrections attestation: docs/CORRECT_01_INDEPENDENT_SIGNATURE_AND_APPEND_ONLY_BOUNDARY.md

**Editorial status:** source-backed experimental technical preprint; neither formal clinical validation nor independent peer review, real human approval or Council product acceptance.
