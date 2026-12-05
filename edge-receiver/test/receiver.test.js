import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { legacyCanonical, shaHex, verifyCorrections, PINNED } from "../src/verify.js";
import { handleRequest } from "../src/worker.js";

const old = JSON.parse(readFileSync(new URL("../../evidence/corrections-attestation-20261201/corrections.json", import.meta.url), "utf8"));
const did = JSON.parse(readFileSync(new URL("../../evidence/corrections-attestation-20261201/did.json", import.meta.url), "utf8"));
const clone = (x) => structuredClone(x);
const url = "https://staging.example/v1/verify/corrections";
const signedCore = Object.fromEntries(Object.entries(old).filter(([k]) =>
  !new Set(["signature", "signature_state", "signature_check", "correction_latency", "note", "fix_requires"]).has(k)));
const fetcher = async (resource) => {
  if (resource === PINNED.sourceUrl)
    return new Response(JSON.stringify(old), { headers: { "content-type": "application/json" } });
  if (resource === PINNED.keyUrl)
    return new Response(JSON.stringify(did), { headers: { "content-type": "application/json" } });
  throw new Error("Unlisted source");
};

test("Real Council 97-record signature validates with independent JS/WebCrypto", async () => {
  const out = await verifyCorrections(old, did);
  assert.equal(out.status, "PASS_PINNED_SOURCE_AND_SIGNATURE");
  assert.equal(out.correctionCount, 97);
  assert.equal(out.signedBodyBytes, 259333);
  assert.equal(out.verifiedContentSha256, PINNED.historicalHead);
  assert.equal(out.ed25519Verified, true);
  assert.equal(out.independentOperatorVerified, false);
  assert.equal(out.scittRfc9943ReceiptVerified, false);
});

test("Exact Python legacy sorted/ASCII canonicalization matches for real source", async () => {
  const bytes = new TextEncoder().encode(legacyCanonical(signedCore));
  assert.equal(bytes.byteLength, 259333);
  assert.equal(await shaHex(bytes), PINNED.historicalHead);
});

test("Signed source data tampering fails closed even if self-check says VALID", async () => {
  const changed = clone(old);
  changed.corrections[0].what_was_wrong = "fake corrected statement";
  changed.signature_check.state = "VALID";
  await assert.rejects(verifyCorrections(changed, did), { code: "BODY_DIGEST_MISMATCH" });
});
test("Removing a correction cannot retain the 97-entry attestation", async () => {
  const changed = clone(old);
  changed.corrections.pop();
  await assert.rejects(verifyCorrections(changed, did), { code: "CORRECTION_COUNT_OR_HEAD" });
});
test("Duplicate correction IDs are rejected", async () => {
  const changed = clone(old);
  changed.corrections[0].id = changed.corrections[1].id;
  await assert.rejects(verifyCorrections(changed, did), { code: "DUPLICATE_OR_MISSING_CORRECTION_ID" });
});
test("Forged Ed25519 bytes are rejected", async () => {
  const changed = clone(old);
  changed.signature.signature = "00".repeat(64);
  await assert.rejects(verifyCorrections(changed, did), { code: "SIGNATURE_INVALID" });
});
test("A changed attestation fails even with the original source body", async () => {
  const changed = clone(old);
  changed.signature.attestation.signed_at = "2026-12-05T00:00:00Z";
  await assert.rejects(verifyCorrections(changed, did), { code: "SIGNATURE_INVALID" });
});
test("DID document must have one exact pinned verification method", async () => {
  const changed = clone(did);
  const method = changed.verificationMethod.find(x => x.id === PINNED.keyId);
  changed.verificationMethod.push(clone(method));
  await assert.rejects(verifyCorrections(old, changed), { code: "DID_METHOD_NOT_UNIQUE" });
});
test("DID public-key substitution is rejected", async () => {
  const changed = clone(did);
  changed.verificationMethod.find(x => x.id === PINNED.keyId).publicKeyJwk.x =
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA";
  await assert.rejects(verifyCorrections(old, changed), { code: "SIGNER_KEY_MISMATCH" });
});
test("Pinned key rotation is a distinct review gate", async () => {
  const custom = { ...PINNED, keyHex: "00".repeat(32) };
  await assert.rejects(verifyCorrections(old, did, custom), { code: "UNAPPROVED_KEY_ROTATION" });
});
test("Changed expected head returns HOLD even when signature itself is valid", async () => {
  const custom = { ...PINNED, historicalHead: "00".repeat(32) };
  const out = await verifyCorrections(old, did, custom);
  assert.equal(out.status, "HOLD_NEW_HEAD_REVIEW_REQUIRED");
  assert.equal(out.ed25519Verified, true);
  assert.equal(out.sourceHeadChangedFromPinnedHistory, true);
});
test("Unsigned wrapper can change without becoming cryptographically assured", async () => {
  const changed = clone(old);
  changed.correction_latency.exact = 99999;
  changed.signature_check = { state: "FORGED_PASS" };
  const out = await verifyCorrections(changed, did);
  assert.equal(out.status, "PASS_PINNED_SOURCE_AND_SIGNATURE");
  assert.ok(out.unsignedFields.includes("correction_latency"));
});
test("Worker health does not claim active source success", async () => {
  const r = await handleRequest(new Request("https://staging.example/v1/health"), fetcher);
  const d = await r.json();
  assert.equal(r.status, 200);
  assert.equal(d.live_source_verified_by_healthcheck, false);
  assert.equal(d.mode, "STAGING_READ_ONLY");
});
test("Live REST path verifies both fixed external sources", async () => {
  let called = [];
  const r = await handleRequest(new Request(url), async (u,opts) => {
    called.push(u);
    assert.equal(opts.redirect, "manual");
    return fetcher(u);
  });
  assert.equal(r.status, 200);
  const d = await r.json();
  assert.equal(d.status, "PASS_PINNED_SOURCE_AND_SIGNATURE");
  assert.equal(d.verifiedContentSha256, PINNED.historicalHead);
  assert.equal(d.x402Payment, "NOT_ATTEMPTED");
  assert.deepEqual(called.sort(), [PINNED.sourceUrl, PINNED.keyUrl].sort());
});
test("No attacker-selected URL or query can be proxied", async () => {
  const r = await handleRequest(new Request(url + "?url=https://example.com"), async () => {
    throw new Error("Must not fetch");
  });
  assert.equal(r.status, 400);
});
test("POST never starts verification or modifies sources", async () => {
  const r = await handleRequest(new Request(url, { method: "POST", body: "{}" }), async () => {
    throw new Error("Must not fetch");
  });
  assert.equal(r.status, 405);
});
test("Unknown route does not fetch", async () => {
  const r = await handleRequest(new Request("https://staging.example/v1/evil"), async () => {
    throw new Error("Must not fetch");
  });
  assert.equal(r.status, 404);
});
test("Upstream 302 redirect is refused rather than followed", async () => {
  const r = await handleRequest(new Request(url), async () =>
    new Response("", { status: 302, headers: { "content-type": "application/json", location: "https://example.com" } }));
  assert.equal(r.status, 503);
  assert.equal((await r.json()).errorCode, "UPSTREAM_NON_200");
});
test("Oversized sources fail before parsing", async () => {
  const r = await handleRequest(new Request(url), async () =>
    new Response("x", { headers: { "content-type": "application/json", "content-length": "999999999" } }));
  assert.equal(r.status, 503);
  assert.equal((await r.json()).errorCode, "UPSTREAM_TOO_LARGE");
});
test("Non-JSON responses fail closed", async () => {
  const r = await handleRequest(new Request(url), async () =>
    new Response("OK", { headers: { "content-type": "text/html" } }));
  assert.equal(r.status, 503);
  assert.equal((await r.json()).errorCode, "UPSTREAM_NON_JSON");
});
test("Network failure fails closed with no sensitive error disclosure", async () => {
  const r = await handleRequest(new Request(url), async () => { throw Error("PRIVATE_SECRET_XYZ"); });
  const out = await r.json();
  assert.equal(r.status, 503);
  assert.equal(out.status, "HOLD_UNVERIFIED");
  assert.equal(out.errorCode, "UPSTREAM_UNAVAILABLE");
  assert.ok(!JSON.stringify(out).includes("PRIVATE_SECRET_XYZ"));
});
test("Tampered upstream corrections return cryptographic HOLD, not 200", async () => {
  const changed = clone(old);
  changed.corrections[0].what_changed = "falsified";
  const r = await handleRequest(new Request(url), async (u) =>
    new Response(JSON.stringify(u === PINNED.sourceUrl ? changed : did),
      { headers: { "content-type": "application/json" } }));
  assert.equal(r.status, 409);
  const d = await r.json();
  assert.equal(d.errorCode, "BODY_DIGEST_MISMATCH");
  assert.equal(d.rootSigningPermitted, false);
});
