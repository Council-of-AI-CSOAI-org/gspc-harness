/** Staging-only, read-only public verification endpoint on Cloudflare Workers.
 * All upstream HTTPS Council source URLs are fixed and bounded (no proxy/SSRF).
 * No credentials, mutable data storage, root signing, purchases or autopromotion.
 */
import { PINNED, VerifyError, verifyCorrections } from "./verify.js";
import { collectPublicSources } from "./public-sources.js";
import { evaluateReadiness } from "./readiness.js";
import { renderReadinessHtml, renderUnavailableHtml } from "./dashboard.js";
import { detachedSelftest } from "./detached-selftest.mjs";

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
function respondHtml(html, status = 200, method = "GET") {
  return new Response(method === "HEAD" ? null : html, { status, headers: {
    ...HEADERS, "content-type": "text/html; charset=utf-8",
    "content-security-policy": "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
  }});
}
async function collectReadiness(fetcher) {
  const [corrections, did] = await Promise.all([
    readBoundedJson(PINNED.sourceUrl, MAX_CORRECTIONS, fetcher),
    readBoundedJson(PINNED.keyUrl, MAX_DID, fetcher),
  ]);
  const signature = await verifyCorrections(corrections, did);
  const sources = await collectPublicSources(fetcher);
  return evaluateReadiness(sources, signature, new Date());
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
  if (url.pathname === "/v1/research/detached-selftest") {
    try {
      return respond(await detachedSelftest(), 200, request.method);
    } catch {
      return respond({status:"HOLD_DETACHED_FIXTURE_VERIFICATION",production_authority:false,newRootSigning:"HOLD",paidAssuranceDelivery:"HOLD"},503,request.method);
    }
  }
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
  if (url.pathname === "/" || url.pathname === "/v1/assurance/readiness") {
    const html = url.pathname === "/";
    try {
      const data = await collectReadiness(fetcher);
      // HTML transport is useful for people; machine consumers must treat HTTP
      // 409 plus explicit HOLD as a prohibition on new claims and payments.
      return html ?
        respondHtml(renderReadinessHtml(data), 200, request.method) :
        respond(data, 409, request.method);
    } catch (error) {
      const code = error instanceof VerifyError ? error.code : "READINESS_INTERNAL_ERROR";
      return html ?
        respondHtml(renderUnavailableHtml(code), 503, request.method) :
        respond({
          schema: "csoai.public-evidence-acceptance/0.1",
          status: "HOLD_UPSTREAM_OR_VERIFIER_FAILURE",
          errorCode: code,
          newRootSigning: "HOLD",
          paidAssuranceDelivery: "HOLD",
          humanApproval: "NOT_ESTABLISHED",
          scope: "NO_POSITIVE_ASSURANCE_WHEN_RETRIEVAL_OR_CRYPTOGRAPHY_FAILS",
        }, 503, request.method);
    }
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
