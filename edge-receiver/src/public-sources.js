/** Bounded, fixed-URL public source capture. No secrets, SSRF, writes, payment,
 *  identity inference, regulatory judgement, or external document rendering.
 */
import { shaHex, VerifyError } from "./verify.js";
import { PUBLIC_SOURCES } from "./readiness.js";

const ALLOWED = new Map(
  Object.entries(PUBLIC_SOURCES).map(([name, spec]) => [spec.url, { name, ...spec }])
);
const MAX_WAIT = 10000;
function fail(code) { throw new VerifyError(code); }

export async function retrievePublicSource(sourceUrl, fetcher = fetch) {
  const spec = ALLOWED.get(sourceUrl);
  if (!spec) fail("PUBLIC_SOURCE_NOT_ALLOWLISTED");
  let response;
  try {
    response = await fetcher(sourceUrl, {
      method: "GET",
      redirect: "manual",
      headers: { accept: spec.type === "xml" ? "application/rss+xml" : "application/json" },
      signal: AbortSignal.timeout(MAX_WAIT),
    });
  } catch {
    fail("PUBLIC_SOURCE_NETWORK_UNAVAILABLE");
  }
  if (response.status !== 200) fail("PUBLIC_SOURCE_NON_200_" + spec.name.toUpperCase());
  const media = (response.headers.get("content-type") || "").toLowerCase();
  if (spec.type === "json" && !media.includes("application/json")) {
    fail("PUBLIC_SOURCE_NOT_JSON_" + spec.name.toUpperCase());
  }
  if (spec.type === "xml" && !media.includes("application/rss+xml") &&
      !media.includes("application/xml") && !media.includes("text/xml")) {
    fail("PUBLIC_SOURCE_NOT_RSS");
  }
  const headerSize = response.headers.get("content-length");
  if (headerSize !== null && Number.isFinite(Number(headerSize)) &&
      Number(headerSize) > spec.maxBytes) fail("PUBLIC_SOURCE_OVERSIZED");
  if (!response.body) fail("PUBLIC_SOURCE_BODY_MISSING");
  const reader = response.body.getReader();
  let total = 0;
  const chunks = [];
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      total += value.byteLength;
      if (total > spec.maxBytes) {
        await reader.cancel();
        fail("PUBLIC_SOURCE_OVERSIZED");
      }
      chunks.push(value);
    }
  } catch (error) {
    if (error instanceof VerifyError) throw error;
    fail("PUBLIC_SOURCE_BODY_READ_FAILED");
  } finally {
    reader.releaseLock();
  }
  const bytes = new Uint8Array(total);
  let pos = 0;
  for (const chunk of chunks) { bytes.set(chunk, pos); pos += chunk.byteLength; }
  let parsed;
  try {
    const decoded = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
    parsed = spec.type === "json" ? JSON.parse(decoded) : decoded;
  } catch { fail("PUBLIC_SOURCE_PARSE_FAILED_" + spec.name.toUpperCase()); }
  return {
    data: parsed,
    sha256: await shaHex(bytes),
    sourceBytes: total,
    httpStatus: response.status,
    contentType: spec.type,
  };
}

export async function collectPublicSources(fetcher = fetch) {
  const entries = Object.entries(PUBLIC_SOURCES);
  // Six sources: within Cloudflare's limit of six concurrent outgoing connections.
  const values = await Promise.all(entries.map(async ([name, spec]) =>
    [name, await retrievePublicSource(spec.url, fetcher)]));
  return Object.fromEntries(values);
}
