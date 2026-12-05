import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";

const dir = new URL("../../evidence/edge-crosscloud-20261205/", import.meta.url);
const get = (file) => readFileSync(new URL(file, dir));
const json = (file) => JSON.parse(get(file).toString("utf8"));
const log = json("openshift-replay.json");
const metadata = json("job-metadata.json");
const manifest = json("openshift-job-definition.json");
const baseline = json("existing-public-health-job.json");
const sha = (bytes) => createHash("sha256").update(bytes).digest("hex");
const expected = "5cd2f75a50c5396076e7eb09bd999e094b1f898fa3f76cf2512a15c660227574";

test("Real completed OpenShift one-off job metadata is internally consistent", () => {
  assert.equal(metadata.job_name, "csoai-edge-crosscloud-replay-20261205");
  assert.equal(metadata.namespace, "nicholastempleman-dev");
  assert.equal(metadata.succeeded, 1);
  assert.equal(metadata.failed, 0);
  assert.ok(Date.parse(metadata.completion_time) >= Date.parse(metadata.start_time));
  assert.equal(metadata.log_source_sha256, sha(get("openshift-replay.json")));
  assert.equal(metadata.job_definition_sha256, sha(get("openshift-job-definition.json")));
  assert.equal(log.host, "RED_HAT_OPENSHIFT_DEV_SANDBOX");
  assert.equal(log.containerImage, metadata.image);
});

test("Actual Red Hat and Cloudflare runtimes agree on the real correction digest", () => {
  assert.equal(log.schema, "csoai.cross-cloud-verifier-replay/0.1");
  assert.equal(log.match, true);
  assert.equal(log.cloudflareHttpStatus, 200);
  assert.equal(log.correctionCount, 97);
  assert.equal(log.correctedBodySha256, expected);
  assert.equal(log.redhatEd25519Verified, true);
  assert.equal(log.cloudflareEd25519Verified, true);
  assert.equal(log.cloudflareWorkerUrl,
    "https://csoai-evidence-receiver-staging.nicholastempleman.workers.dev/v1/verify/corrections");
});

test("Pinned executable source agrees with committed source-file SHA-256", () => {
  const source = readFileSync(new URL("../src/verify.js", import.meta.url));
  assert.equal(log.verifierGitCommit, "ca2c7885c6f1dfdf949fec8e4f330b1ddefd56d1");
  assert.equal(log.verifierSourceSha256, sha(source));
  assert.equal(log.verifierSourceSha256,
    "b8ad82fe80a13f2ecb4a58b91a6ca19797253f7945acb44aff6785c36aa261c2");
});

test("Staging job is read-only, finite, nonprivileged and one-off", () => {
  assert.equal(manifest.kind, "Job");
  assert.equal(manifest.spec.backoffLimit, 0);
  assert.equal(manifest.spec.template.spec.restartPolicy, "Never");
  assert.equal(manifest.spec.template.spec.containers.length, 1);
  const c = manifest.spec.template.spec.containers[0];
  assert.equal(c.image, log.containerImage);
  assert.deepEqual(c.securityContext.capabilities.drop, ["ALL"]);
  assert.equal(c.securityContext.allowPrivilegeEscalation, false);
  assert.ok(c.resources.requests.memory === "64Mi");
  assert.equal(manifest.spec.template.spec.containers[0].env, undefined);
});

test("Existing, separately authored public-health job correctly held stale publications", () => {
  assert.equal(baseline.schema, "csoai.public-evidence-cross-venue-readback/0.1");
  assert.equal(baseline.verdict, "HOLD_PUBLICATION_FRESHNESS_OR_SOURCE_SCOPE");
  assert.equal(baseline.source_status.root.state, "HOLD_STALE");
  assert.ok(baseline.source_status.root.age_hours > baseline.source_status.root.max_age_hours);
  assert.equal(baseline.source_status.feed.state, "HOLD_STALE");
  assert.ok(baseline.source_status.feed.age_days > baseline.source_status.feed.max_age_days);
  assert.equal(baseline.source_status.gspc.axis_count, 34);
  assert.equal(baseline.source_status.gspc.all_axes_independently_measured_on_current_models, false);
  assert.equal(baseline.source_status.capsules.n_capsules_total, 10629);
});

test("No verified signature is promoted into SCITT, human authority, customers or signing", () => {
  assert.equal(log.independentOrganisation, false);
  assert.equal(log.scittReceiptVerified, false);
  assert.equal(log.appendOnlyConsistencyVerified, false);
  assert.equal(log.realHumanApproval, "NOT_OBTAINED");
  assert.equal(log.newCouncilRootSigned, false);
  assert.equal(log.x402Payment, "NOT_ATTEMPTED");
  assert.equal(baseline.qualified_human_decision_performed, false);
  assert.equal(baseline.root_and_capsule_signature_verification_performed, false);
});
