import { open } from "node:fs/promises";
import { appraiseEvalHubExport } from "../src/evalhub.js";

const [jobId, jobPath, manifestPath, cardPath, ...extra] = process.argv.slice(2);
if (!jobId || !jobPath || !manifestPath || !cardPath || extra.length) {
  console.error("Usage: node edge-receiver/bin/appraise-evalhub.js JOB_ID JOB_JSON RAW_MANIFEST RAW_CARD");
  process.exitCode = 64;
} else {
  const [jobBytes, manifestBytes, cardBytes] = await Promise.all(
    [jobPath, manifestPath, cardPath].map(readOptionalRecord),
  );
  const record = await appraiseEvalHubExport({ expectedJobId: jobId, jobBytes, manifestBytes, cardBytes });
  console.log(JSON.stringify(record, null, 2));
  if (record.disposition === "HOLD") process.exitCode = 2;
}

async function readOptionalRecord(path) {
  let handle;
  try {
    handle = await open(path);
  } catch (error) {
    if (error.code === "ENOENT") return undefined;
    throw error;
  }
  try {
    const { size } = await handle.stat();
    if (size > 4 * 1024 * 1024) throw new Error("Input exceeds the evidence record size limit");
    return await handle.readFile();
  } finally {
    await handle.close();
  }
}
