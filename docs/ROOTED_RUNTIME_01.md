# ROOTED-RUNTIME-01 — evidence lineage and portable runtime

Research-only, 3 December 2026. This prototype extends the existing document-lineage gate and references the archived CORRECT-01 receipt; it does not replace Council capsule formats, existing signing infrastructure, or the separate OpenShift console integration.

## Operational scope

- Reuse the existing Council OpenShift panel and Llama Stack provider: https://github.com/CSOAI-ORG/councilof-ai/tree/master/integrations/openshift-console-plugin.
- Dev Spaces is a development workspace on an existing cluster, not a cluster provisioner. The free shared Developer Sandbox is a temporary, quota-limited environment, not a permanent production host.
- Rootless Podman host isolation and cryptographic roots are independent concepts. A non-root workload may produce a proof candidate without possessing release authority.
- The pinned Red Hat UBI Python 3.12 image manifest-list digest was observed via the public registry. A digest pin is not an SBOM, signature verification or a vulnerability assessment. Track and review new versions rather than freezing an outdated base forever.

## Research protocol

The test fixture anchors the digest of the existing archived correction-verification receipt; the original archived source and DID signature were separately rerun using the existing verifier. Graph relations, sources apart from the receipt, policy, runtime, measurements, receivers and supersessions are synthetic. Node IDs bind typed parent references and payload digests, not a guarantee that every payload is available or truthful. A checkpoint commits to the sorted node-ID Merkle set, count, sequence, predecessor checkpoint hash, derived hold closure and research-only authority. Explicit supersession records bind old and replacement source IDs. The reference validator rejects missing and incorrectly typed parents, ambiguous replacements and replacement cycles. Historical nodes are not changed; affected downstream capsules and simulated receivers are held. A replacement requires a new measurement and a new capsule ID.

The ephemeral Ed25519 ceremony exercises signing and verification of a checkpoint, binding the hold set and authority field; altered root, predecessor, holds, authority and wrong key are rejected. This is NOT a Council root ceremony, not post-quantum signing, not independent witnessing, trusted timestamping, non-equivocation or authenticated human approval. A signer could publish competing checkpoint histories; a separately witnessed log and trust policy are still needed. No production release or x402 payment is authorized.

## Reproduce and inspect

    python3 -m unittest discover -s tests -p test_rooted_capsule.py -v
    python3 deployment/rooted-capsule/ceremony_test.py
    python3 tools/rooted_capsule.py --receipt evidence/corrections-attestation-20261201/verified_receipt.json
    python3 deployment/rooted-capsule/render_job.py > /tmp/rooted-job.json

The JSON reports hold the actual deterministic graph and ceremony control outcomes. CI is designed to compare exact host and rootless Podman output bytes. It must be checked before claiming container execution. The rendered namespace Job uses a digest-pinned UBI base, immutable source ConfigMap, no service-account token, no privilege escalation, read-only filesystem, resource limits and a selector-scoped ingress/egress deny policy. Network policy enforcement requires a compatible CNI. These manifests are not a claim of a live OpenShift run.

For an authorized Sandbox namespace only, confirm identity, context, quotas and policy first; use server-side dry-run and review the rendered resources before applying. Do not attach public routes, install cluster-wide operators, broaden RBAC, create secrets or use real production keys for this research job. For permanent staging use an approved cluster, pinned and signed artifact images, validated Tekton/Argo CD integration, and an external receiver. Keep Cloudflare public edge, private Access/Tunnel and R2 proof storage separate from the issuer. R2 retention is not independent proof of non-equivocation.

## Next operational gate

Measure parity across separately administered environments (actual Linux container, live OpenShift namespace, external receiver); bind the runtime image digest, build attestation, actual run evidence and human approval under existing Council authority. Report verified distinct receivers, coverage of required provenance roles, freshness, selective hold recall/precision, replay agreement and correction delivery latency separately. Counts of roots or downloads do not measure truth, safety, independent adoption or interoperability. Do not count simulated receiver nodes as adoption.
