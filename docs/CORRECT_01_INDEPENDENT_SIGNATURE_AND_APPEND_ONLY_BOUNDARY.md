# CORRECT-01 — Independent verification of Council's live correction attestation

**Council for the Safety of Artificial Intelligence | technical research report | 1 December 2026**

**Evidence class:** real public HTTPS acquisition and independent source-byte digest / Ed25519 verification, plus isolated adversarial mutation controls. This is not a claim of append-only storage, external peer review, human approval, a new root ceremony, paid x402 delivery or scientific truth of each correction.

## Research problem

A correction service may return a status of VALID even when its published metadata, historic completeness or assertions are not protected by a signature. The relevant interoperability question is what an unrelated verifier can recompute from exact publicly delivered bytes using a separately retrieved issuer identity and public key.

We tested Council's public corrections JSON, the DID document hosted at the Council's distinct csoai.org origin, and the *exact detached attestation* format published by Council. We did not trust the response's self-reported signature status as a verification primitive. We used standard Python SHA-256 and an independently constructed Ed25519 verification step.

## Methods and observed source provenance

- The public corrections service https://councilof.ai/api/corrections returned HTTP 200 and 280,301 JSON bytes at 2026-12-01T03:55:49Z. The archived raw source SHA-256 is 440450c96555474020aabb4389abae0d1dbbb77a1985beae414fb6c4788ffb20.
- The DID document https://csoai.org/.well-known/did.json returned HTTP 200 and 6,420 bytes, archived SHA-256 539ac2f563d139f8d5150ab3d31862fbbaacb2bd62106f03811e5d4181e86d28. The DID subject is did:web:csoai.org.
- The corrections source contained **97** entries. Signed-body canonicalization is the source-declared legacy format: Python JSON keys sorted, compact separators and ASCII encoding. Strip only these unsigned wrapper fields: signature, signature_state, signature_check, correction_latency, note and fix_requires.
- The resulting **259,333** canonical bytes produce SHA-256 **5cd2f75a50c5396076e7eb09bd999e094b1f898fa3f76cf2512a15c660227574**, equal to the signed attestation content_id and signature.id.
- Extract the sole DID verification method did:web:csoai.org#board-attestation-1, decode its Ed25519 JWK public key and compare it with the signer value. Both equal public key hex **9367cf59be9cb72bbc9796adf056201ec1c58adfeaa13f83b2c5b754d6c20170**.
- Verify the detached Ed25519 signature over the *canonical attestation object*, which commits to the correction-body hash and 97-entry count, using this DID public key. The cryptographic verification **passed** independently of the source's own VALID flag.

The exact raw correction and DID bytes, acquisition SHA-256 and machine-verifiable result are versioned under evidence/corrections-attestation-20261201. The reconstruction code lives in tools/verify_public_corrections.py. This is one dated source snapshot, not a complete longitudinal data audit.

## Results

| Check | Result | Meaning |
| --- | --- | --- |
| Archived public source SHA-256 | MATCH | Same bytes as the acquired snapshot |
| Canonical signed body | 259,333 bytes / MATCH | Body commits to 97 records |
| Detached Ed25519 attestation | VALID | Key from a separately retrieved DID method verifies signature over the attestation |
| Attestation issuer key vs DID JWK | MATCH | Claimed public key is consistent across the two retrieved sources |
| Self-reported signature_check | NOT USED | Changed local self-report does not change independent verdict |
| correction_latency wrapper | UNSIGNED | The signed core excludes latency aggregate fields |
| Append-only historical storage | NOT CLAIMED | The source says no append-only property is claimed |
| New Council root, real humans, outside recipient | NOT RUN | No authority or delivery claimed |

A further controlled counterexample demonstrates why the distinction matters: changing the public response's correction_latency.exact from its observed value to 999 leaves the core signature valid. That does **not** mean the live service was changed or compromised; it illustrates that the statistic is outside the signed commitment. The retrieved latency metadata declared 2 exact, 7 upper-bound and 88 unmeasured cases. No confidence or completeness claim is inferred from that unsigned summary.

## Falsification and negative controls

The test suite includes actual archived source acceptance and 12 other controls: changed correction text with a forged self-check VALID, removal of a record, changed detached attestation, corrupted Ed25519 signature, substituted or duplicate DID public key, mismatched claimed signer, changed unsigned wrapper status, changed unsigned latency, false append-only policy claim and tampered acquisition digest. Each has explicit expected accept/reject semantics. Source may remain semantically false even with a valid signature; cryptography proves issuer-controlled bytes, not correctness.

The verifier intentionally does not turn a valid attestation into verified human approval, legal compliance, irrevocable storage, non-equivocation, real-time continuity, reissued root or a complete independent transparency-service receipt.

## How this informs the next root ceremony and human-in-the-loop charter

1. **Before release:** prove exact source and score integrity, reviewed applicable article and corpus edition, approved correction scope and authenticated human-authority records as required by a concrete charter policy. Preserve false/unknown states.
2. **Before signing:** use the *existing* Council issuer and protected root-ceremony controls; bind the correction event, predecessor/replacement identifier, affected claims, source and reviewed method hashes. Never silently rewrite prior signed artefacts.
3. **After signing:** obtain independent third-party receiver proof, inclusion/non-equivocation or separately witnessed append-only checkpoints and corrected recipient acknowledgment. The present public attestation does not supply all these claims.
4. **For operational monitoring:** link source changes from documents and datasets to downstream models, GSPC measurements, claim maintenance, corrected source epochs, approval expiration and separately enforced stop/hold decisions; preserve unaffected work.
5. **For x402:** sell only duly authorised evidence assembly or fresh computation with an actual settled-payment and delivered-byte receipt, never a purported compliance grade or 402 challenge alone.

The earlier controlled PDF-01 study demonstrates scoped source holds with test-only human keys; SCORE-GATE-01 demonstrates why raw metric integrity must precede signing; EMERG-01 and x402 challenge experiments establish only their documented component boundaries. CORRECT-01 now adds genuine independently recomputed signing evidence from an already live Council surface, without claiming a new root.

## Known limitations, publication quality and next study

The cryptographic verification was independently implemented and checked against a distinct DID retrieval, but both sources are published by Council-related infrastructure. An independent organisation has **not** reproduced the study. The DID assertion and key-control governance are not independently identity-proofed. The public corrections store does not claim append-only storage. The source can omit corrections that were never published, and a valid signed snapshot cannot prove temporal completeness. Dynamic latency fields are not signed. No actual Synthea, formal Croissant 1.1 validation or global regulatory compliance was tested here.

**Next falsifiable study:** archive at least two sequential independently timestamped correction revisions, verify signatures and previous-head linkage, and have an outside party verify non-equivocation and recipient correction delivery under documented key/authority rotation and outage controls. Preregister false omission/tamper controls, and report time-to-detect/correct using signed event timestamps. Human reviewers decide correction applicability; signer release and real MEOK control-plane effect must be separate observable gates.

## Exact reproduction

Use a Python 3.11 or 3.13 environment with cryptography 46.0.7 and the repository's archived files; no network call or private key is required to reproduce:

    python tools/verify_public_corrections.py evidence/corrections-attestation-20261201
    python -m unittest discover -s tests -p 'test_corrections_independent_signature.py' -v

The verification receipt is evidence/corrections-attestation-20261201/verified_receipt.json. All observations and limitations are independently inspectable, but acceptance by an outside reviewer remains open.
