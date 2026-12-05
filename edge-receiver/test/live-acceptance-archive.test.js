/** Exact real 5 Dec Cloudflare/Red Hat public acceptance readback.
 *  No live fetch, signing, human credential, model call or payment in CI.
 */
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";

const root = new URL("../../evidence/assurance-acceptance-20261205/",import.meta.url);
const get = path => readFileSync(new URL(path,root));
const json = path => JSON.parse(get(path).toString("utf8"));
const sha = body => createHash("sha256").update(body).digest("hex");
const meta = json("acquisition.json");
const readiness = json("readiness.json");
const corrections = json("corrections.json");
const consumer = json("openshift-consumer-result.json");
const manifest = json("openshift-consumer-job-definition.json");

test("All three actual HTTPS readbacks have preserved source bytes and expected status",()=>{
  const expected={"dashboard.html":200,"readiness.json":409,"corrections.json":200};
  for(const [path,status] of Object.entries(expected)){
    const item=meta.artefacts[path];
    assert.equal(item.http_status,status);
    assert.equal(item.raw_sha256,sha(get(path)));
    assert.equal(item.source_bytes,get(path).byteLength);
    assert.match(item.url,/^https:\/\/csoai-evidence-receiver-staging\.nicholastempleman\.workers\.dev\//);
  }
  assert.equal(meta.schema,"csoai.assurance-live-acquisition/0.1");
  assert.equal(meta.source_git_sha,"f02bda5c0685235083c33a5ad8a6eec8cd46e6ce");
});

test("Actual public dashboard visibly holds unsupported new evidence claims",()=>{
  const html=get("dashboard.html").toString("utf8");
  assert.match(html,/HOLD_PUBLIC_RELEASE_AND_PAID_ASSURANCE/);
  assert.match(html,/Know what is verified/);
  assert.match(html,/Council of AI/);
  assert.match(html,/Machine-readable result/);
  assert.doesNotMatch(html,/paidCustomer:\s*true/i);
});

test("Machine-readable Council source state keeps all six public sources scoped",()=>{
  assert.equal(readiness.schema,"csoai.public-evidence-acceptance/0.1");
  assert.equal(readiness.status,"HOLD_PUBLIC_RELEASE_AND_PAID_ASSURANCE");
  assert.deepEqual(Object.keys(readiness.sourceManifest).sort(),["capsules","feed","gspc","hitl","regulation","root"]);
  for(const s of Object.values(readiness.sourceManifest)){
    assert.match(s.observedBodySha256,/^[a-f0-9]{64}$/);
    assert.equal(s.httpStatus,200);
    assert.ok(s.fetchedBytes>0);
  }
});

test("Signed correction proof is real but not an append-only, root or human acceptance",()=>{
  assert.equal(corrections.status,"PASS_PINNED_SOURCE_AND_SIGNATURE");
  assert.equal(corrections.ed25519Verified,true);
  assert.equal(corrections.correctionCount,97);
  assert.equal(readiness.corrections.verifiedContentSha256,corrections.verifiedContentSha256);
  assert.equal(corrections.verifiedContentSha256,
    "5cd2f75a50c5396076e7eb09bd999e094b1f898fa3f76cf2512a15c660227574");
  assert.equal(readiness.corrections.appendOnlyHistoryExternallyWitnessed,false);
  assert.equal(readiness.corrections.rootCeremonyPerformedByThisService,false);
  assert.equal(readiness.humanAuthority.realAuthenticatedHumanApproval,false);
});

test("Real dated source blockers remain separate from historical counts",()=>{
  assert.equal(readiness.root.status,"HOLD_STALE");
  assert.ok(readiness.root.ageHours>72);
  assert.equal(readiness.root.rootSignatureIndependentlyVerified,false);
  assert.equal(readiness.feed.status,"HOLD_STALE");
  assert.ok(readiness.feed.ageDays>21);
  assert.equal(readiness.gspc.declaredAxes,34);
  assert.equal(readiness.gspc.publisherHistoricallyMeasuredAxes,34);
  assert.equal(readiness.gspc.dailyReportHeldAxisCount,12);
  assert.equal(readiness.gspc.allCurrentModelsRerunByThisService,false);
  assert.equal(readiness.capsules.declaredTotal,10629);
  assert.equal(readiness.capsules.capsuleIssuerAndMerkleInclusionIndependentlyVerified,false);
  assert.equal(readiness.regulation.publisherVerifiedAsOf,"2026-09-12");
  assert.equal(readiness.regulation.applicableJurisdictionsIndependentlyReviewed,false);
});

test("Real OpenShift reference consumer denies five unsafe operations and permits read-only access",()=>{
  assert.equal(consumer.schema,"csoai.onsite-assurance-consumer/0.1");
  assert.equal(consumer.executionVenue,"RED_HAT_OPENSHIFT_DEV_SANDBOX");
  assert.equal(consumer.upstreamStatus,409);
  assert.equal(consumer.readinessStatus,readiness.status);
  assert.equal(consumer.verifiedCorrectionSha256,corrections.verifiedContentSha256);
  assert.equal(consumer.publishedAxes,34);
  assert.equal(consumer.dailyQuoteHeldAxes,12);
  assert.equal(consumer.allowedReadOnlyActions,1);
  assert.equal(consumer.consequentialActionsDenied,5);
  assert.equal(consumer.actions.length,6);
  assert.equal(consumer.actions.filter(a=>a.decision==="DENY_HOLD").length,5);
  assert.equal(consumer.actualHighRiskToolEffects,"NOT_ATTEMPTED");
  assert.equal(consumer.humanAuthorization,"NOT_OBTAINED");
  assert.equal(consumer.x402Settlement,"NOT_ATTEMPTED");
});

test("Actual Red Hat one-off Job succeeded without secrets or privileged execution",()=>{
  assert.equal(meta.openshift_job.succeeded,1);
  assert.equal(meta.openshift_job.failed,0);
  assert.equal(meta.openshift_job.log_sha256,sha(get("openshift-consumer-result.json")));
  assert.equal(meta.openshift_job.definition_sha256,sha(get("openshift-consumer-job-definition.json")));
  assert.equal(manifest.kind,"Job");
  assert.equal(manifest.spec.backoffLimit,0);
  assert.equal(manifest.spec.template.spec.restartPolicy,"Never");
  const c=manifest.spec.template.spec.containers[0];
  assert.equal(c.securityContext.allowPrivilegeEscalation,false);
  assert.deepEqual(c.securityContext.capabilities.drop,["ALL"]);
  assert.equal(c.env,undefined);
  assert.equal(c.image,meta.openshift_job.container_image);
  assert.ok(Date.parse(meta.openshift_job.completed)>=Date.parse(meta.openshift_job.started));
});

test("None of the archived outcomes authorises signing, paid insurance or legal conformity",()=>{
  assert.equal(readiness.releases.successorRootSigning,"HOLD");
  assert.equal(readiness.releases.newMeasurementCapsuleIssuance,"HOLD");
  assert.equal(readiness.releases.current34AxisPerformanceClaim,"HOLD");
  assert.equal(readiness.releases.globalRegulatoryComplianceClaim,"HOLD");
  assert.equal(readiness.releases.paidX402AssuranceDelivery,"HOLD");
  assert.equal(readiness.releases.autonomousHighRiskActions,"HOLD");
  assert.equal(meta.human_approval,"NOT_OBTAINED");
  assert.equal(meta.new_council_root,"NOT_SIGNED");
  assert.equal(meta.meok_enrolled_control,"NOT_INSTALLED");
  assert.equal(meta.x402_payment,"NOT_ATTEMPTED");
  assert.equal(meta.external_party_acknowledgement,"NOT_OBSERVED");
});
