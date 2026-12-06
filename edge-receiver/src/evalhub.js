import { isDeepStrictEqual } from "node:util";
import { shaHex } from "./verify.js";

const OCI_IMAGE_MANIFEST = "application/vnd.oci.image.manifest.v1+json";
const OCI_EVALUATION_CARD = "application/vnd.eval-hub.evaluation-card.v1+json";
const SHA256 = /^sha256:[a-f0-9]{64}$/;
const MAX_BYTES = 4 * 1024 * 1024;

const notes = {
  MATCHED_EXPORT: "The evaluation card matches the selected job and the exported bytes.",
  SELECTED_JOB_MISSING: "The selected job record is unavailable.",
  WRONG_JOB: "The returned job or evaluation card identifies a different run.",
  RUN_CLOSED_WITHOUT_RESULT: "The operator reports a failed or cancelled evaluation.",
  RUN_NOT_FINAL: "The operator has yet to report a completed or partially failed evaluation.",
  EXPORT_FAILED: "The job reports a completed evaluation stage and an OCI export failure.",
  EXPORT_NOT_CONFIRMED: "The job record does not confirm that the evaluation card was exported.",
  ARTIFACT_UNAVAILABLE: "The job reports an export, but the manifest or card bytes are unavailable.",
  INTEGRITY_MISMATCH: "The retained bytes differ from a recorded digest or size.",
  CONTEXT_MISMATCH: "The card reports a different model or benchmark configuration.",
  RESULT_MISMATCH: "The card reports a different evaluation state or benchmark results.",
  INVALID_RECORD: "The supplied record is malformed or outside the supported OCI card format.",
};

function readObject(bytes) {
  if (!(bytes instanceof Uint8Array) || bytes.length === 0 || bytes.length > MAX_BYTES) {
    throw new TypeError("Expected a nonempty byte array within the record limit");
  }
  const value = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes));
  if (!value || typeof value !== "object" || Array.isArray(value)) {
    throw new TypeError("Expected a JSON object");
  }
  return value;
}

async function digest(bytes) {
  return "sha256:" + await shaHex(bytes);
}

function matchBenchmarks(job, statuses, card) {
  if (!Array.isArray(job) || !Array.isArray(statuses) || !Array.isArray(card) ||
      statuses.length === 0 || statuses.length !== card.length || job.length > statuses.length) {
    return false;
  }
  const results = new Map(job.map(entry => [entry.benchmark_index, entry]));
  const statusIndices = new Set(statuses.map(entry => entry.benchmark_index));
  if (results.size !== job.length || statusIndices.size !== statuses.length) return false;

  // Compare a multiset, including aborted benchmarks whose card row carries only status.
  const remaining = card.map(item => projectBenchmark(item, item.status));
  for (const status of statuses) {
    const index = status.benchmark_index;
    if (!Number.isSafeInteger(index) || index < 0) return false;
    const entry = results.get(index);
    if (!entry && !["failed", "cancelled"].includes(status.status)) return false;
    if (entry && (entry.id !== status.id || entry.provider_id !== status.provider_id)) return false;
    results.delete(index);

    const projected = projectBenchmark(entry ?? status, status.status);
    const match = remaining.findIndex(item => isDeepStrictEqual(item, projected));
    if (match < 0) return false;
    remaining.splice(match, 1);
  }
  return results.size === 0;
}

function matchContext(job, card) {
  return typeof job.model?.name === "string" && job.model.name.length > 0 &&
    Array.isArray(job.benchmarks) && job.benchmarks.length > 0 &&
    isDeepStrictEqual(job.model, card.context?.model) &&
    isDeepStrictEqual(job.benchmarks, card.context?.benchmarks);
}

function projectBenchmark(item, status) {
  if (typeof item?.id !== "string" || typeof item?.provider_id !== "string" || typeof status !== "string") {
    throw new TypeError("Benchmark identity and state are required");
  }
  return { id: item.id, providerId: item.provider_id, status, metrics: item.metrics ?? null };
}

// Appraise captured bytes for one selected job. This path has no network or keys.
// A matched export remains an unsigned producer report for review.
export async function appraiseEvalHubExport({ expectedJobId, jobBytes, manifestBytes, cardBytes }) {
  if (typeof expectedJobId !== "string" || expectedJobId.trim() === "") {
    throw new TypeError("Select the expected job from the submission record");
  }
  let reportedRunState = null;
  let reportedExportState = null;
  let actualManifestDigest = null;
  let actualCardDigest = null;
  const outcome = (status) => ({
    schema: "csoai.evalhub-oci-appraisal/0.1",
    jobId: expectedJobId,
    reportedRunState,
    reportedExportState,
    evidenceState: status,
    manifestDigest: actualManifestDigest,
    cardDigest: actualCardDigest,
    disposition: status === "MATCHED_EXPORT" ? "REVIEW_ONLY" : "HOLD",
    explanation: notes[status],
    releaseAuthority: "NOT_ESTABLISHED",
    runtimeAttestation: "NOT_EVALUATED",
  });

  try {
    if (jobBytes == null) return outcome("SELECTED_JOB_MISSING");
    const job = readObject(jobBytes);
    if (job.resource?.id !== expectedJobId) return outcome("WRONG_JOB");
    reportedRunState = typeof job.status?.state === "string" ? job.status.state : null;
    if (["failed", "cancelled"].includes(reportedRunState)) return outcome("RUN_CLOSED_WITHOUT_RESULT");
    if (!["completed", "partially_failed"].includes(reportedRunState)) return outcome("RUN_NOT_FINAL");

    const oci = job.results?.oci;
    reportedExportState = typeof oci?.status?.state === "string" ? oci.status.state : null;
    if (reportedExportState === "failed") return outcome("EXPORT_FAILED");
    const expectedManifestDigest = oci?.evaluation_card?.oci_digest;
    if (reportedExportState !== "completed" || !SHA256.test(expectedManifestDigest)) {
      return outcome("EXPORT_NOT_CONFIRMED");
    }
    if (manifestBytes == null || cardBytes == null) return outcome("ARTIFACT_UNAVAILABLE");

    const manifest = readObject(manifestBytes);
    actualManifestDigest = await digest(manifestBytes);
    if (actualManifestDigest !== expectedManifestDigest) return outcome("INTEGRITY_MISMATCH");
    if (manifest.annotations?.evaluation_job_id !== expectedJobId) return outcome("WRONG_JOB");

    const layer = manifest.layers?.[0];
    if (manifest.schemaVersion !== 2 || manifest.mediaType !== OCI_IMAGE_MANIFEST ||
        !Array.isArray(manifest.layers) || manifest.layers.length !== 1 ||
        layer?.mediaType !== OCI_EVALUATION_CARD ||
        !Number.isSafeInteger(layer.size) || layer.size < 1 || !SHA256.test(layer.digest)) {
      return outcome("INVALID_RECORD");
    }
    if (!(cardBytes instanceof Uint8Array) || cardBytes.length > MAX_BYTES) return outcome("INVALID_RECORD");
    actualCardDigest = await digest(cardBytes);
    if (layer.size !== cardBytes.length || layer.digest !== actualCardDigest) return outcome("INTEGRITY_MISMATCH");

    const card = readObject(cardBytes);
    if (card.metadata?.evaluation_job_id !== expectedJobId) return outcome("WRONG_JOB");
    if (!matchContext(job, card)) return outcome("CONTEXT_MISMATCH");
    if (card.results?.status?.state !== reportedRunState ||
        !matchBenchmarks(job.results?.benchmarks, job.status?.benchmarks, card.results?.benchmarks)) {
      return outcome("RESULT_MISMATCH");
    }
    return outcome("MATCHED_EXPORT");
  } catch (error) {
    if (error instanceof SyntaxError || error instanceof TypeError) return outcome("INVALID_RECORD");
    throw error;
  }
}
