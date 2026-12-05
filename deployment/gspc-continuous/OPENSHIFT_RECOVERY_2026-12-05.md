# OpenShift recovery and index-chain audit — 5 December 2026

## Reconciliation and rollout

At 01:33 UTC authenticated context nicholastempleman-dev (new namespace) had three bound PVCs and four enabled research CronJobs (continuous, model, financial facts and effect-binding). Existing base PR #16 advanced from 6875de0 to 6e70e318f5bb1370b01fb0e0bde83fdc1c958939 (five new openshift-facts files only); merged that exact research base into draft PR #18, no master/production merge. 73 Node receiver tests, 3 receiver manifest tests and 11 facts tests passed locally. Latest-head CI at merge 568c593: receiver and rooted-real-evidence PASS, live-ubi-receiver FAIL because all three external probes were unobservable; live bootstrap itself recorded a 48-report receipt with four source integrity checks passing. Preserve the gate failure, do not weaken MATCH requirement.

Updated ONLY the existing receiver code volume and source-bundle annotation with resourceVersion guarded patch, server dry-run and verified exact previous code (6875de0). Old immutable bundle 7e1bdaadf194 retained. New immutable bundle 2ace0629a3b1c85c8b7fccde041415ecd927c292f2378cc325d5b1b75c759d33. Existing schedule */15, PVC, image, security, resource limits and all other spec fields unchanged. Initial config comparison rejected server-defaulted fields before any mutation; second checked all declared container fields and preserved other spec exactly. No new network exposure, namespace privileges or payment.

## Actual readbacks

Three bounded jobs mounted existing PVCs read-only, no service-account token, reused pinned existing images and code. Receiver checked 67 historical receipt bodies, all their links and report manifests (4,101,385 bytes), then ran actual updated bootstrap in ephemeral /tmp, using the previous eligible slot as predecessor. New receipt b95f56fa1a9600204cf3cb027da736547154cfd817ea4fd9bd7850136c1cf454, 48 reports, 4/4 source integrity, 3 roots committed, 48 persistent review cases. This is a separate BOOTSTRAP, not a replacement scheduled receipt; stored history untouched. M4 replay of exact bootstrap bytes and all report manifests passed. External interoperability HOLD (three unobservable probes). Facts verifier: 3 stored runs (2 financial COMPLETED, 1 effect-binding COMPLETED), 42 outputs hash-checked, zero problems. Facts run completeness does not establish scientific success on every axis; existing effect-binding producer is listed-server discovery only and remains UNMEASURED on binding. Model verifier: 4 saved actual runs from Dec 4/5; full receipt chain, raw run hashes, model file, pinned task and scorer, all 96 item rows, prompt hashes, both parser labels and counts recomputed. 24 distinct frozen items per run, not 96 independent items. No quoted scores or new training, no production approval.

## Cloudflare/HF availability

Cloudflare research workers.dev health route returned HTTP 404/1042; both hosted JS/Rust probe routes returned 404, HF probe 503. HF management connector returned 429; did not retry aggressively or attempt to bypass. Authenticated D1 read-only query verified 119 records (slots 1995856–1995974), latest Dec 4 09:30:01.724Z. No public route was re-enabled; intended access policy and reason for interruption must be confirmed, not override possible security decisions. Oracle scheduled receiver remained operational at 01:30 slot 1996038 with memory/review committed and interoperability HOLD. Same-owner infrastructure, not independent witnesses.

## Index audit

Existing Council #5282 exact head 6d83f5dbd573f0518a48087d152b3f98f975414a supersedes #5253. Actual pinned candidate index and signature/anchors/OTS bytes retrieved; existing pinned receiver verifies four integrity checks against candidate and live official source. OTS check proves expected header/digest binding, not Bitcoin attestation (candidate says PENDING_CALENDAR_COMMITMENT). Archived 30 Nov seq37 -> 2 Dec seq38 -> 3 Dec seq39 -> 4 Dec seq40: all three exact predecessor SHA-256, root, date, sequence and gap relations pass. Dec 1 is a declared gap, not fabricated. Independent offline RFC6962-shaped hash tree calculation over all 12 actual pinned leaf lists: all 12 counts/strict ascending uniqueness/batch roots match; 10,629 unique global leaf IDs, global root and tree over batch roots match. Same root as live Nov 30; zero fresh adapters. No claim to have verified all underlying capsule bodies, child record signatures or actual fresh measurements. Public candidate fixture and standalone replay code retained. No new signing, official index publication or production release.

## Reproduction and remaining gates

Evidence: evidence/openshift-recovery-20261205/. Run:
    python3 deployment/gspc-continuous/index-audit/verify_index.py deployment/gspc-continuous/evidence/openshift-recovery-20261205/index-fixture

Pending actual updated scheduled receiver readback (separate from validated bootstrap), public Cloudflare and HF route availability, full producer cadence and official regulatory freshness, qualified human case disposition and external witness/acceptance. Root writer and release freeze preserved.
