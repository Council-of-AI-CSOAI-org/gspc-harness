# DEPLOYMENT-EVIDENCE-01 — compact measurements, renewable proofs and deployment gates

3 December 2026 | research prototype | NOT production accepted.

## Question and relation to prior work
Can a receiver check a compact measurement against a separately managed hybrid proof, and reject unsafe promotion of a benchmark objective into a deployment decision? This extends the research questions in CORRECT-01, SCORE-GATE-01 and EMERG-01. It does not replace their verifiers, modify production capsule formats or assert that the existing trust chain is quantum secure.

## Method and results
Run `python3 tools/deployment_evidence_study.py --output /tmp/deployment-evidence-study.json` with Python 3 and OpenSSL 3.5+ supporting all five algorithms. The committed JSON is one observed run. Timing includes CLI startup; 5 trials per algorithm are not a reliable performance benchmark. Test keys are generated in a temporary directory and destroyed. No real Council key or signature is used.

- E01: real OpenSSL Ed25519, ML-DSA-44/65/87 and SLH-DSA-SHA2-128s signing and verification. 25 valid trials, 10 algorithm-level tamper rejects, 8 hybrid-policy controls including downgrade, missing algorithm and wrong trusted key. Raw payload 276 bytes; with digest 372 bytes; inline hybrid JSON 4,925 bytes; detached proof JSON 4,628 bytes. These are synthetic serialization sizes, not existing GSPC capsule sizes. The detached proof must remain retrievable and be checked against pinned trust policy; total transfer/storage is not reduced. Proof renewal/expiry/revocation/transparency and historical anchoring remain unimplemented.
- E02: 64 random-salted synthetic commitments, 64 valid openings and 64 rejected altered openings, raw marker absent in each disclosure. Length leaks, commitment is not encryption or proof of inference. No Belfort inference run.
- E03: exhaustive 128 binary policy fixtures; objective-only accepts 64 (63 false accepts by the specified policy), gate accepts 1; zero mismatches. This is a constructed policy fixture, not an observed agent failure rate.
- E04: bounded five-event finite-state exploration (7,776 traces, 38,880 transitions). Independent history oracle checks allow/hold decisions; intentional mutations must produce false accepts. Not Lean, unbounded verification or a deployed executor.
- E05: original synthetic file manifest accepted, tampered, missing, extra and attacker-recomputed untrusted manifest rejected against independently pinned digest. No live infrastructure penetration testing.
- E06: fixed seed 1,000 one-change synthetic schedules. 60-second polling mean 29.645s, ideal instant event notification 0s by construction, event-plus-poll mean 3.347s with 116 dropped events; worst delay 59s. Assumes instantaneous processing, no false events, and reliable polling; not measured operational latency.

## Decision boundary
Use GSPC for measurement; independently reconstruct and validate artifact evidence; check operational relevance and critical failures; separately enforce authenticated human authorization and freshness; release only under existing Council authority. MEOK may discover or propose, not grant its own approval. Hashes and signatures do not establish scientific truth. No production signing, charge, legal compliance, independent review or customer adoption is claimed.

## Next falsifiable integration
Apply the receiver to pinned, public real coding-agent traces with independent operator labels, objective/scorer provenance, critical effects and correction effort. Compare against score-only and existing score gate on a held-out distribution. Use paired model runs for confidential inference only once provider exposes a consented client-key interface; report latency, accuracy, metadata exposure and evidence gaps. Use a separate reviewer, no self-issued approval, and existing freeze/ceremony policies.

References: NIST FIPS 204 https://csrc.nist.gov/pubs/fips/204/final ; NIST FIPS 205 https://csrc.nist.gov/pubs/fips/205/final ; AAAI Bridge https://bench-to-evidence.github.io/ ; Belfort limitations https://bel.belfortlabs.com/about/limitations . AI-assisted code and research drafting, awaiting human verification.
