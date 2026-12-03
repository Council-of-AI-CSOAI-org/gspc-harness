# SOVOS-XR-01 | Reproducible rooted evidence across enterprise-compatible runtimes

3 December 2026 · Council of AI / MEOK research · scoped engineering evidence; no production authority.

## Executive finding
One pinned synthetic evidence protocol was recomputed in Python on Red Hat Universal Base Image (rootless Podman on Linux CI) and a hosted Hugging Face CPU Basic Docker Space, and in a separate JavaScript/Web Crypto implementation on Cloudflare Workers. All three produced identical base-fixture bytes (SHA-256 5bb061de664b847a4b24c2754649e94e11a7d92ffc1a025dbf552977f1d2f0e1). This is portability evidence for a restricted deterministic schema, not a claim of full SOVOS interoperability, OpenShift deployment, independent organisational reproduction, cryptographic trust across all providers or AI safety.

## Methods
Base reference: gspc-harness commit 5d98712963f8c66351bf335f5a366eb7972fd620; archived CORRECT-01 receipt digest is a source reference, all graph relations are synthetic. Pinned image registry.access.redhat.com/ubi9/python-312@sha256:fe8ca882d4a0168b1761ce4baaccd85c800eaffef63f9a130d0d4a74ea26424a. The Cloudflare worker recomputes IDs, Merkle roots, lineage and hold closure using Web Crypto; it does not return a hard-coded report. HF serves the pinned Python implementation. The base fixture is exactly the archived JSON serialization. The eight fixed patterns enumerate all masks over three independent synthetic source branches; an oracle based on mask bits checks affected versus unaffected capsules. Replacement measurements receive fresh IDs. The public HTTP APIs expose fixed read-only fixtures only; no user-provided code, arbitrary remote URLs, production keys or customer records.

## Results
| Test | Observed |
|---|---:|
| Base runtime output agreement | 3/3 |
| Repeat public base HTTP reads | 20/20 exact |
| Root-change masks | 8 |
| Live pattern reads (2 endpoints x 8) | 16/16 exact |
| Original rootless graph unit controls | 16/16 |
| Original test-key signature controls | 6/6 |

| Changed source mask (decimal) | Held original capsules | Unaffected original capsules |
|---:|---:|---:|
| 0 | 0 | 3 |
| 1, 2, 4 | 1 | 2 |
| 3, 5, 6 | 2 | 1 |
| 7 | 3 | 0 |

The ten repeated base reads per live endpoint produced client-observed median HTTPS roundtrip 73.714 ms (Cloudflare) and 247.951 ms (HF), observed from the owner's Mac. They are not a compute benchmark or reliability SLA; no cold-start distribution, independent regions or load test were measured. A preliminary variant request received HTTP 403 with the default client request headers; subsequent requests using the named research user agent succeeded. The readback reports contain actual timestamps, digests and counts. Invalid paths and POSTs are explicitly tested and no mutation capability is supplied.

## Reproducible artefacts
- GitHub rootless CI: https://github.com/Council-of-AI-CSOAI-org/gspc-harness/actions/runs/47023574053
- Cloudflare: https://sovos-rooted-evidence-lab-20261203.nicholastempleman.workers.dev/evidence ; latest variation deployment version 4502b0ad-743b-4fae-a4c3-b220a3aff68d
- HF Space: https://huggingface.co/spaces/Nicholastempleman/sovos-rooted-evidence-lab ; commit e161847132e8f1fef3eb874c65e868467a804d90 ; CPU Basic (temporary sleep policy applies).
- Both live endpoints support /variant/0 through /variant/7.
- scripts: deployment/sovos-cross-runtime/readback.py and verify_variants.py ; reports/2026-12-03-sovos-*.json.
- Ansible Core playbook verifies exact pinned bodies, scope and authority fields for both endpoints. No mutation/remediation. Workflow also builds the HF adapter in a rootless container and compares eight patterns with the pinned live manifest. Only claim these jobs after successful CI receipts.

## Proposed operating architecture (not yet deployed)
GitHub remains source of truth. OpenShift runs workloads and Kubernetes controllers; Dev Spaces provides reproducible development workspaces; Tekton/Argo CD provide build/release/GitOps; Ansible Core/AAP or Event-Driven Ansible reconciles approved external infrastructure actions and collects read-only evidence. Cloudflare Access/Tunnel protects private control endpoints; Workers provide lightweight public verification; R2 may store detachable proof envelopes after retention and security policy review. HF and Kaggle remain research/artifact endpoints rather than production control planes. Existing OpenShift evidence panel/Llama Stack provider should be reused, not duplicated.

A capsule is immutable passive evidence, never an executable agent with implicit authority. An isolated ephemeral Kubernetes Job or sandboxed VM may be attached by evidence ID under policy; resource limits, no ambient secrets, network allowlists, scoped identities, explicit cancellation and human approval are separate. SovSpace, RSI Dream, ASI Evolve and Light Society may propose evidence branches; independent measurement and human review decide applicability; an existing authorized issuer may then commit a checkpoint. No vote count proves truth. No self-authorized recursive expansion, auto-spend, irreversible action or root release. Preserve original capsule ID, separate successor and revocation state.

## Limitations and next gate
This is finite synthetic engineering conformance and HTTP readback, not live OpenShift workload execution or the full MEOK system. Rootless execution is not a perfect sandbox. The providers are controlled by the same owner. The restricted JSON canonicalization is not a general cross-language RFC 8785 implementation. Source availability, independent key identity, append-only witness/non-equivocation, actual model measurements, external reproduction, active source watching, operational remediation and production authority remain open. Developer Sandbox credentials/namespace are missing from inspected infrastructure; no paid cluster, production DNS change or enterprise AAP subscription was made. Do not use current Macs for heavy VM installs below the existing 5 GiB free-space floor. Next: authorized namespace server dry-run, CPU Job, output digest parity, actual receiver receipt and policy-reviewed Ansible orchestration.
