# THR-01 two-host source readback

**1 December 2026 — INTERNAL cross-host reproduction, not external assessment or Council signature verification.**

The M2 ran the source experiment at 03:08:47.061088Z under Python 3.11.15. The M4 independently fetched the same five URLs and replayed at 03:10:12.541268Z under Python 3.11.14. Both machines passed **34/34** source/claim controls.

Both observed: CISA 1,766 to 1,808 with 42 additions, 76 modified existing, zero removals; Council 10,629 capsules across 12 batches with five daily NOT_UPDATED; x402 catalogue 130 rows, 89 DELIVERED, 14 REFUSED, 1 MISMATCH, 26 UNMEASURED.

**Exact cross-host source hashes (all five match):**

- cisa_before: 3aa9cf3c01f116362a29d111702979175453c425e3733bde80fc4f6f8e2294e5
- cisa_after: 05be4bfcfd70004c57756f02231e308e4273cd0c0ae513695c91bf45de483b3d
- capsule_index: f6c9e4af25064a0c9583bc51e781ef33206c3ca5b1b493a0d8320344b66e6345
- x402_catalogue: a48a6c68a2df938433c2b1e207cc5e92db68889dd967ca6e808826a5be102476
- external_use: e18aeeb1b6cabd9eca3e990b3b8feaa57abafe90c41ed3019f5695a69b5c02b2

The envelope digest differs because the observation timestamp differs, not because input sources or computed metrics differed. Both machines use the **same code**, so this shows bounded reproducibility, not independent implementations or third-party judgement.

No real cloud attack, guarded model output, issuer signature, actual payment, recipient acknowledgment, or global GSPC 34-axis certification was tested.
