import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { appraiseEvalHubExport } from "../src/evalhub.js";

// Captured from upstream EvalHub 9c1660e using its deterministic local test adapter.
const cases = [
  ["completed", "7c699140-f481-4cdf-ad94-1cf66b364351", "completed", "completed", "MATCHED_EXPORT"],
  ["partially-failed", "97a14c78-c8b9-450a-ac62-77c7eef9a4e4", "partially_failed", "completed", "MATCHED_EXPORT"],
  ["completed-card-refused", "2ce05574-fb0a-43c4-a29f-32937449917d", "completed", "failed", "EXPORT_FAILED"],
  ["completed-no-export", "9d859d43-f505-4f44-9645-55b177812668", "completed", null, "EXPORT_NOT_CONFIRMED"],
];

for (const [name, expectedJobId, runState, exportState, evidenceState] of cases) {
  test("exact upstream archive " + name, async () => {
    const read = file => readFile(new URL("fixtures/evalhub/" + name + "/" + file, import.meta.url));
    const input = { expectedJobId, jobBytes: await read("job-status.raw.json") };
    if (exportState === "completed") {
      input.manifestBytes = await read("child-0-manifest.raw.json");
      input.cardBytes = await read("card-layer.raw.json");
    }
    const observed = await appraiseEvalHubExport(input);
    assert.equal(observed.reportedRunState, runState);
    assert.equal(observed.reportedExportState, exportState);
    assert.equal(observed.evidenceState, evidenceState);
    assert.equal(observed.disposition, evidenceState === "MATCHED_EXPORT" ? "REVIEW_ONLY" : "HOLD");
  });
}


// The pinned card builder emits status rows even if a failed benchmark has no result row.
test("preserves a partial card with a status-only failed benchmark", async () => {
  const name = "partially-failed";
  const read = file => readFile(new URL("fixtures/evalhub/" + name + "/" + file, import.meta.url));
  const job = JSON.parse(await read("job-status.raw.json"));
  const failedIndex = job.status.benchmarks.find(entry => entry.status === "failed").benchmark_index;
  job.results.benchmarks = job.results.benchmarks.filter(entry => entry.benchmark_index !== failedIndex);
  const input = {
    expectedJobId: job.resource.id,
    jobBytes: Buffer.from(JSON.stringify(job)),
    manifestBytes: await read("child-0-manifest.raw.json"),
    cardBytes: await read("card-layer.raw.json"),
  };
  const observed = await appraiseEvalHubExport(input);
  assert.equal(observed.reportedRunState, "partially_failed");
  assert.equal(observed.evidenceState, "MATCHED_EXPORT");
  assert.equal(observed.disposition, "REVIEW_ONLY");

  job.results.benchmarks = [];
  const missingCompleted = await appraiseEvalHubExport({
    ...input, jobBytes: Buffer.from(JSON.stringify(job)),
  });
  assert.equal(missingCompleted.evidenceState, "RESULT_MISMATCH");
  assert.equal(missingCompleted.disposition, "HOLD");
});
