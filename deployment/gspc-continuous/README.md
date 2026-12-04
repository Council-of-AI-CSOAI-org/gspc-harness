# GSPC Continuous — 80/20 research receiver

3 December 2026. A read-only observation system, not an autonomous issuer or a replacement for the existing model-measurement pipeline.

## Existing components reused
- Pinned Council evidence receiver from CSOAI-ORG/councilof-ai at 6d5525efc2994f09cb7382db8e5d7efb961516a4; unchanged verification/projection functions with replaced bounded fetch transport.
- Existing public GSPC board, corrections ledger, capsule index, signature, timestamp file commitment and pinned DID.
- Existing Python, JavaScript and Rust/Wasm rooted-evidence research fixtures and expected digests.
- Cloudflare Workers + D1 and the existing Oracle Linux recovery host. No paid plan upgrade or new compute instance.

## Operation
Every 15 minutes the Cloudflare Worker is configured to fetch seven fixed public sources, check signed evidence, calculate explicit freshness and quotation holds, and compare one of eight synthetic graph patterns across three endpoints. A dedicated Oracle cron runs the same module with an append-only-by-application file receiver and a lock. No arbitrary URL, model, user input or execution authority is accepted. The public Worker exposes GET only; no bootstrap endpoint, token or write API is enabled.

The D1 and file receipts record the slot, time, source digests, previous receipt digest, observed changes, missed slots and explicit scope. The prior receipt is checked before append. Duplicate slots are not rerun. Unobservable sources are never converted into zero measurements. A stale heartbeat fails closed. Oracle stops below 2 GiB available or above a 256 MiB receipt budget; archive review is then required. Hash linkage is not independent witnessing or a cryptographic signature over the receiver's own history.

Public research service:
https://gspc-continuous-research-20261203.nicholastempleman.workers.dev/
GET /api/latest, /api/history, /api/health.

## Observed execution
- 15 Node unit tests passed.
- Oracle BOOTSTRAP slot 1995854 and SCHEDULED slot 1995855 both recorded. Both receipt hashes and the predecessor link rechecked on the M4. The raw receipts are included under evidence/.
- Both Oracle observations verify board, corrections, index signature and timestamp file commitment; all three synthetic interoperability endpoints match their pinned results.
- State remains REVIEW_REQUIRED: dated capsule index 2026-11-30 and 12 adapters none marked FRESH. The historical board reports 34 measured axes; 0 of 14 model comparisons are separated, 7 ties, 7 untested. 12 quotation holds. No new model measurements.
- Cloudflare deployment configured and HTTP history reachable; a persisted scheduled receipt must be checked before claiming cloud scheduled execution. A 503 awaiting first observation is intentional, not a healthy measurement claim.
- Oracle /evac-bulk had zero available space: 812 abandoned tmp_pack files (19,736,720,672 bytes) older than 24 hours were removed after process/open-file checks. Valid pack/index files were left untouched. 19 GiB available afterward. Legacy health rerun still failed because the admission Git mirror depends on a missing alternate object store. GPU measurement and admission remain stale. Existing cron entries were preserved; the new read-only entry was added with a separate marker and a private prior-crontab backup.
- Red Hat Developer Sandbox login and live namespace remain unresolved. No cluster or production changes made.

## Reproduce
\`node --test deployment/gspc-continuous/edge/reconcile.test.mjs\`
\`node deployment/gspc-continuous/run-once.mjs /path/to/private-receipts BOOTSTRAP\`
For Cloudflare, create a dedicated D1 database, replace the placeholder in a private wrangler.local.toml, apply schema.sql, deploy and verify an actual scheduled receipt. Do not publish local account configuration. The committed config has a placeholder intentionally.

## Acceptance boundary
This measures observation integrity, freshness and synthetic interoperability, not new model performance or production readiness. Existing Council approval/signing gates remain intact. To proceed to continuous model measurement: repair canonical object-store connectivity, validate the CPU/GPU run queue and budget, run independently reproducible real model evaluations, verify raw score denominators, obtain human approval and separately verify publication. Do not release based solely on successful monitoring.
