# Reactive review ledger — GSPC/SOVOS, 4 December 2026

## Purpose
The existing memory detects per-cycle revalidation triggers. A later quiet cycle must not erase a pending review. This version stores a deterministic case ledger inside the same observation receipt. Stable case identifiers bind the report ID and schema. Existing evidence holds and new reaction triggers are distinct; repeated triggers update the case without opening duplicates. A recovered or quiet signal remains pending. No case closure, authorisation, assignment, external action, signing or production publication is implemented.

## Acceptance
66 Node tests and three OpenShift manifest render tests pass locally. The actual 05:30 public receipt is replayed into 26 initial cases. Mutation tests on copies of live evidence: DID change opens 48 cases; following quiet cycle retains 48 (26 active, 22 quiet pending); a restored quotation does not close its previous case; missing memory preserves 26 prior cases and adds an explicit system failure case; a failed prior ledger cannot silently reset. Altered case state/counts, recomputed fabricated closure and modified predecessor are rejected. All APIs are read-only. The offline archive verifier also replays any committed review ledgers. These are controlled tests, not evidence of real source attacks or human decisions.

## Scope and limitations
Bounded to 128 open report identities; overflow or invalid predecessor fails closed. The schema does not yet support authenticated human disposition, independent identity, qualified actor roles, case lifecycle generations after a future authorised closure, or archival compaction. The ledger begins when first committed, not at the beginning of GSPC history. It is a hash-linked first-party operational record, not a consensus ledger. All existing measurement, freshness and production release holds remain intact. The same receiver, D1, Oracle history and OpenShift renderer are reused.
