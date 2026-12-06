import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import test from "node:test";
import { appraiseEvalHubExport } from "../src/evalhub.js";

// Synthetic OCI records with the wire fields used by EvalHub's local OCI test.
const jobId = "selected-job";
const bytes = value => Buffer.from(JSON.stringify(value));
const digest = value => "sha256:" + createHash("sha256").update(value).digest("hex");
const benchmark = { id: "arc_easy", provider_id: "lm_evaluation_harness", metrics: { acc: 0.8 }, status: "completed" };
const secondRun = { ...benchmark, metrics: { acc: 0.5 } };
const model = { name: "reported-model", url: "http://localhost:9999" };
const parameters = [1, 2].map(num_examples => ({
  id: "arc_easy", provider_id: "lm_evaluation_harness", parameters: { num_examples },
}));

function fixture({ runState = "completed", cardState = runState, cardJobId = jobId,
                   manifestJobId = jobId, jobIdReturned = jobId, cardResults = [benchmark, secondRun],
                   exportState = "completed", reportedLayerSize,
                   layerType = "application/vnd.eval-hub.evaluation-card.v1+json",
                   cardModel = model, cardBenchmarks = parameters } = {}) {
  const cardBytes = bytes({
    metadata: { evaluation_job_id: cardJobId },
    context: { model: cardModel, benchmarks: cardBenchmarks },
    results: { status: { state: cardState }, benchmarks: cardResults },
  });
  const manifestBytes = bytes({
    schemaVersion: 2,
    mediaType: "application/vnd.oci.image.manifest.v1+json",
    layers: [{ mediaType: layerType, digest: digest(cardBytes), size: reportedLayerSize ?? cardBytes.length }],
    annotations: { evaluation_job_id: manifestJobId },
  });
  const jobBytes = bytes({
    resource: { id: jobIdReturned },
    model, benchmarks: parameters,
    status: { state: runState, benchmarks: [benchmark, secondRun].map((entry, benchmark_index) => ({
      id: entry.id, provider_id: entry.provider_id, benchmark_index, status: entry.status,
    })) },
    results: {
      benchmarks: [benchmark, secondRun].map((entry, benchmark_index) => ({ ...entry, benchmark_index })),
      oci: { status: { state: exportState }, evaluation_card: { oci_digest: digest(manifestBytes) } },
    },
  });
  return { expectedJobId: jobId, jobBytes, manifestBytes, cardBytes };
}

test("matching unsigned export preserves digest and has review-only disposition", async () => {
  const input = fixture({ cardResults: [secondRun, benchmark] });
  const result = await appraiseEvalHubExport(input);
  assert.equal(result.evidenceState, "MATCHED_EXPORT");
  assert.equal(result.cardDigest, digest(input.cardBytes));
  assert.equal(result.manifestDigest, digest(input.manifestBytes));
  assert.equal(result.disposition, "REVIEW_ONLY");
  assert.equal(result.releaseAuthority, "NOT_ESTABLISHED");
  assert.equal(result.runtimeAttestation, "NOT_EVALUATED");
});

test("retains partially failed run even if its export matches", async () => {
  const result = await appraiseEvalHubExport(fixture({ runState: "partially_failed" }));
  assert.equal(result.reportedRunState, "partially_failed");
  assert.equal(result.evidenceState, "MATCHED_EXPORT");
  assert.equal(result.disposition, "REVIEW_ONLY");
});

const negative = [
  ["job absent", { ...fixture(), jobBytes: undefined }, "SELECTED_JOB_MISSING"],
  ["job belongs to another submission", fixture({ jobIdReturned: "other-job" }), "WRONG_JOB"],
  ["run still processing", fixture({ runState: "running" }), "RUN_NOT_FINAL"],
  ["job reported cancelled", fixture({ runState: "cancelled" }), "RUN_CLOSED_WITHOUT_RESULT"],
  ["completed job export failed", fixture({ exportState: "failed" }), "EXPORT_FAILED"],
  ["completed job card unavailable", { ...fixture(), cardBytes: undefined }, "ARTIFACT_UNAVAILABLE"],
  ["completed job manifest unavailable", { ...fixture(), manifestBytes: undefined }, "ARTIFACT_UNAVAILABLE"],
  ["manifest names another job", fixture({ manifestJobId: "other-job" }), "WRONG_JOB"],
  ["card names another job despite valid digests", fixture({ cardJobId: "other-job" }), "WRONG_JOB"],
  ["layer media type wrong", fixture({ layerType: "application/json" }), "INVALID_RECORD"],
  ["card names a different reported model", fixture({ cardModel: { ...model, name: "different" } }), "CONTEXT_MISMATCH"],
  ["card changes benchmark parameters", fixture({ cardBenchmarks: [...parameters].reverse() }), "CONTEXT_MISMATCH"],
  ["layer byte count wrong", fixture({ reportedLayerSize: 1 }), "INTEGRITY_MISMATCH"],
  ["card repeats one result and omits another", fixture({ cardResults: [benchmark, benchmark] }), "RESULT_MISMATCH"],
  ["card reports another benchmark state", fixture({ cardResults: [benchmark, { ...secondRun, status: "failed" }] }), "RESULT_MISMATCH"],
  ["card reports another job outcome", fixture({ cardState: "partially_failed" }), "RESULT_MISMATCH"],
  ["job JSON malformed", { ...fixture(), jobBytes: Buffer.from("{") }, "INVALID_RECORD"],
];
const changed = fixture();
negative.push(["card reserialized", { ...changed, cardBytes: Buffer.concat([changed.cardBytes, Buffer.from("\n")]) }, "INTEGRITY_MISMATCH"]);
negative.push(["manifest reserialized", { ...changed, manifestBytes: Buffer.concat([changed.manifestBytes, Buffer.from("\n")]) }, "INTEGRITY_MISMATCH"]);

for (const [name, input, state] of negative) {
  test(name, async () => {
    const result = await appraiseEvalHubExport(input);
    assert.equal(result.evidenceState, state);
    assert.equal(result.disposition, "HOLD");
    assert.equal(result.releaseAuthority, "NOT_ESTABLISHED");
  });
}

test("missing card preserves the completed run as a separate field", async () => {
  const result = await appraiseEvalHubExport({ ...fixture(), cardBytes: undefined });
  assert.equal(result.reportedRunState, "completed");
  assert.equal(result.evidenceState, "ARTIFACT_UNAVAILABLE");
});

test("requires a job ID supplied by the caller", async () => {
  await assert.rejects(appraiseEvalHubExport({ ...fixture(), expectedJobId: "" }), TypeError);
});
