# SOVOS — runtime and research acceptance record (3 December 2026)

## Observed runtime outcomes
| Lane | Evidence | Disposition |
|---|---|---|
| Cloudflare Rust/Wasm | 16/16 live readbacks; eight graph and eight ordered growth results | PASS — synthetic research |
| Oracle x86-64 Linux | CI-produced binary copied to existing authorized VM; 16/16 output digests identical to live Wasm | PASS — native, on-demand, no persistent daemon |
| Red Hat UBI | Earlier rootless Podman Linux CI parity on PRs #13/#14 | PASS — earlier Python prototype, not Rust on a live OpenShift cluster |
| Hugging Face | Earlier CPU Basic Docker research runtime | Retained as public research/distribution; not primary operational dependency |
| M4 developer workstation | Official archive digests checked; oc 5.0.1, kubectl v1.36.2, Podman remote 6.2.1 installed in ~/.local/bin | PASS — CLI only |
| Authenticated OpenShift project | Existing kubeconfig contains orbstack only; no verified Red Hat namespace | HOLD |
| Podman Linux VM / OpenShift Local | Insufficient disk; no machine created | HOLD |
| Oracle research backup | Selected source/evidence archive restored byte-identically and restored code reproduced 16 live reads | PASS — scoped backup only |
| Cloudflare R2 | Read-only listing unavailable; no bucket created or changed | HOLD |

## Intended platform
Use existing OpenShift integration and GSPC harness. Dev Spaces is the development workspace; OpenShift hosts workloads; Ansible reconciles infrastructure and collects evidence; existing Council governance and human authorization control releases; Rust verifier is portable across the edge and Linux; Oracle is a distinct recovery/runtime lane. Keep GitHub as canonical source and Hugging Face as research distribution. Do not equate three providers with three restorable backups. Avoid paid provisioning until an owner-approved budget and tenant/storage policy are established.

## Measurement and release gates
Maintain separate metrics: verified evidence role coverage, replay agreement, changed-source hold scope, fresh vs stale dependencies, proof length, correction propagation, independent receiver diversity and restoration success. No composite trust score from node counts. Preserve immutable payload identity; append new observations and corrections via separately versioned authenticated checkpoints. CT-style inclusion and consistency proofs demonstrate a prefix relation between supplied roots, not truth, source availability or non-equivocation. Authoritative prior roots require issuer policy and independent witnesses. No real human authorization, real model quality, production key operation, full SOVOS integration or independent external review was established in these studies.

## Reproducible receipts
- PR #15: https://github.com/Council-of-AI-CSOAI-org/gspc-harness/pull/15
- Linux Rust build: https://github.com/Council-of-AI-CSOAI-org/gspc-harness/actions/runs/47027392169
- Live read-only Rust/Wasm: https://sovos-rust-root-growth-lab.nicholastempleman.workers.dev/
- Existing Red Hat UBI experiment: https://github.com/Council-of-AI-CSOAI-org/gspc-harness/actions/runs/47026075908
- reports/2026-12-03-sovos-oracle-rust-parity.json
- reports/2026-12-03-sovos-oracle-restore.json

## Next operational acceptance boundary
Use an authenticated owner namespace (never request token in chat), namespace-scoped dry run, non-root workload, explicit resource budgets and read-only evidence. Run the same verifier on OpenShift, compare pinned expected outputs, test network policy and real independent receiver. Before production, validate signed images, access scope, runtime identity, rollback, backup restore and separate key recovery. No cluster-wide changes or production deployment made.
