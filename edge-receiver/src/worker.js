/** Staging-only, read-only public verification endpoint on Cloudflare Workers.
 * Only two fixed HTTPS Council source URLs may be fetched (no proxy/SSRF).
 * No credentials, mutable data storage, root signing, purchases or autopromotion.
 */
import { PINNED, VerifyError, verifyCorrections } from "./verify.js";

const MAX_CORRECTIONS = 750_000;
const MAX_DID = 20_000;
const MAX_WAIT_MS = 10_000;
const HEADERS = {
  "content-type": "application/json; charset=utf-8",
  "cache-control": "no-store",
  "x-content-type-options": "nosniff",
  "referrer-policy": "no-referrer",
};
function respond(data, status = 200, method = "GET") {
  return new Response(method === "HEAD" ? null : JSON.stringify(data, null, 2) + "\n",
    { status, headers: HEADERS });
}
async function readBoundedJson(url, max, fetcher) {
  // Fixed call-site URLs only. Never derive remote URLs from query/body/headers.
  if (![PINNED.sourceUrl, PINNED.keyUrl].includes(url)) {
    throw new VerifyError("SOURCE_NOT_ALLOWLISTED");
  }
  let response;
  try {
    response = await fetcher(url, {
      method: "GET", redirect: "manual",
      headers: { accept: "application/json" },
      signal: AbortSignal.timeout(MAX_WAIT_MS),
    });
  } catch {
    throw new VerifyError("UPSTREAM_UNAVAILABLE");
  }
  if (response.status !== 200) throw new VerifyError("UPSTREAM_NON_200");
  if (!(response.headers.get("content-type") || "").toLowerCase().includes("application/json")) {
    throw new VerifyError("UPSTREAM_NON_JSON");
  }
  const size = Number(response.headers.get("content-length"));
  if (Number.isFinite(size) && size > max) throw new VerifyError("UPSTREAM_TOO_LARGE");
  if (!response.body) throw new VerifyError("UPSTREAM_BODY_MISSING");
  const reader = response.body.getReader();
  let total = 0;
  const chunks = [];
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      total += value.byteLength;
      if (total > max) {
        await reader.cancel();
        throw new VerifyError("UPSTREAM_TOO_LARGE");
      }
      chunks.push(value);
    }
  } finally {
    reader.releaseLock();
  }
  const merged = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    merged.set(chunk, offset);
    offset += chunk.byteLength;
  }
  try {
    return JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(merged));
  } catch {
    throw new VerifyError("UPSTREAM_INVALID_JSON");
  }
}
export async function handleRequest(request, fetcher = fetch) {
  const url = new URL(request.url);
  if (!["GET", "HEAD"].includes(request.method)) {
    return respond({ status: "METHOD_NOT_ALLOWED" }, 405, request.method);
  }
  if (url.search || url.hash) return respond({ status: "BAD_REQUEST" }, 400, request.method);
  if (url.pathname === "/v1/health") {
    return respond({
      service: "csoai-independent-evidence-receiver",
      mode: "STAGING_READ_ONLY",
      live_source_verified_by_healthcheck: false,
      cryptographic_verification_endpoint: "/v1/verify/corrections",
      external_organisation_approval: "NOT_OBTAINED",
      scitt_transparency_service: "NOT_IMPLEMENTED",
    }, 200, request.method);
  }
  if (url.pathname !== "/v1/verify/corrections") {
    return respond({ status: "NOT_FOUND" }, 404, request.method);
  }
  try {
    const [corrections, did] = await Promise.all([
      readBoundedJson(PINNED.sourceUrl, MAX_CORRECTIONS, fetcher),
      readBoundedJson(PINNED.keyUrl, MAX_DID, fetcher),
    ]);
    const result = await verifyCorrections(corrections, did);
    return respond({
      ...result,
      verifiedAt: new Date().toISOString(), // observation only, not a trusted TSA
      sourceUrl: PINNED.sourceUrl,
      didUrl: PINNED.keyUrl,
      comparisonHead: PINNED.historicalHead,
    }, result.status.startsWith("PASS") ? 200 : 409, request.method);
  } catch (error) {
    const code = error instanceof VerifyError ? error.code : "INTERNAL_VALIDATION_ERROR";
    return respond({
      schema: "csoai.edge-verification-result/0.1",
      status: "HOLD_UNVERIFIED",
      errorCode: code,
      verified: false,
      rootSigningPermitted: false,
      buyerPaymentPermitted: false,
      note: "No cryptographic or legal assurance may be inferred from a failed readback.",
    }, code.startsWith("UPSTREAM") ? 503 : 409, request.method);
  }
}
export default {
  async fetch(request) {
    return handleRequest(request, fetch);
  },
};
