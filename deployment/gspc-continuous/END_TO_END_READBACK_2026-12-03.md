# End-to-end GSPC research readback — 3 December 2026

## Real model candidate
Two real local MLX runs of the existing public 24-item governance bank, 4/24 correct each, 24/24 label agreement. No independent inference, no legal/compliance verdict, no confidence interval below n=30, no approved board score or production capsule. Eight replay/tamper tests passed. The unsigned research dependency graph grows 6→8 nodes; exact output independently replayed on Oracle and in a rootless pinned Red Hat UBI Python container. Graph file SHA-256 5b6c8ede9cef1e7ca064a517a1edb2670590ad37c9719f4432769d88eafab1ef. See model-eval/README.md and raw receipts.

## Receiver portability
- Oracle scheduled read-only receipt verified; legacy GPU/admission pipeline remains stale and the legacy Git alternate is missing. Testing another local object store failed connectivity (123,195 matching error lines, including unresolved historical refs/objects). Not a safe replacement. No production refs or admission changed.
- Red Hat UBI Node rootless Linux CI fetched real sources and verified all four checks and the cross-runtime probes. Archived evidence/ubi-live-receipt.json, successful workflow https://github.com/Council-of-AI-CSOAI-org/gspc-harness/actions/runs/47031674351. Initial CI artifact readback failed on private file ownership; fixed via podman unshare, not by weakening receipt permission.
- Cloudflare hosted first real scheduled event at 04:00 UTC was SOURCE_UNOBSERVABLE; retained rather than overwritten. Local Workerd initially rejected compatibility date 2026-12-03 (installed runtime supports 2026-10-02); at supported date, the test found unsupported redirect:'error'. Replaced with redirect:'manual' plus strict HTTP 200 requirement. Corrected local scheduled handler wrote D1 and verified all four checks and all three probes; state REVIEW_REQUIRED for stale index/adapters. This is local test execution, not a successful hosted corrected observation. Corrected hosted deployment version d1062f65-a719-41b6-8f83-a552e6ebf0ed, same 15-minute schedule; first corrected hosted receipt not yet observed at deployment readback.
- Suspended OpenShift CronJob, immutable ConfigMap and 1 GiB PVC generated and tested. No live cluster authentication, admission, or persistence verified. Red Hat browser login remains blank.
- No production release, new paid cloud resource, or issuer signing. New model measurement currently manual research; the recurring receiver verifies evidence and source drift, it does not perform repeated model inference.

## Source and test references
Cloudflare Cron Triggers documentation: https://developers.cloudflare.com/workers/configuration/cron-triggers/ (propagation may take up to 15 minutes; local tests are not deployed invocations).
Cloudflare Workers limits: https://developers.cloudflare.com/workers/platform/limits/ (plan-specific CPU budgets; actual hosted execution required).
All reports, receipts, model candidate and deployment files are in draft PR #16.
