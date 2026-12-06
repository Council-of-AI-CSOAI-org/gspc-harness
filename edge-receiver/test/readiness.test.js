import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { evaluateReadiness, PUBLIC_SOURCES } from "../src/readiness.js";
import { collectPublicSources, retrievePublicSource } from "../src/public-sources.js";
import { verifyCorrections, VerifyError, PINNED } from "../src/verify.js";
import { handleRequest } from "../src/worker.js";

const corrections = JSON.parse(readFileSync(new URL("../../evidence/corrections-attestation-20261201/corrections.json", import.meta.url), "utf8"));
const did = JSON.parse(readFileSync(new URL("../../evidence/corrections-attestation-20261201/did.json", import.meta.url), "utf8"));
const now = new Date("2026-12-05T02:25:00.000Z");
const clone = x => structuredClone(x);
const axes = ["governance","safety","provenance","continuity","conformance","openness",
"machinery-conformity","care","cross-reality","detector-interop","art5-safeguard","swarm",
"affect","jail","effect-binding","provenance-controls","reserve-attestation",
"regulatory-framework","distribution-integrity","custody-disclosure","ai-adoption-components",
"labour-components","humanoid-labour-index","lab-practice","company-practice",
"measurer-integrity","harness-fidelity","interop-conformance","humanoid-deployment",
"regulator-transparency","interpretability-reproducibility","claim-maintenance",
"serving-fidelity","watchdog-ingest"];
function fixtures() {
  const out = {
    root:{schema:"https://councilof.ai/schema/public-root-v1.json",
      as_of:"2026-11-21T23:11:50Z",merkle_root:"a".repeat(64),card_count:452},
    feed:"<rss version=\"2.0\"><channel><item><pubDate>Mon, 26 Oct 2026 04:00:34 GMT</pubDate></item></channel></rss>",
    capsules:{schema:"csoai.measurement-capsule-index/0.3",
      as_of:"2026-11-30T21:12:21Z",n_capsules_total:10629,batches:Array.from({length:12},()=>({}))},
    gspc:{schema:"csoai.gspc-axes/0.5",axes:axes.map(axis=>({axis,status:"MEASURED"})),
      daily_report_quotation:{policy_as_of:"2026-11-22",held_axes:{
        governance:"C-2026-1120-02","claim-maintenance":"C-2026-1120-03"}}},
    regulation:{schema:"csoai.regulation-deadlines/0.1",verified_as_of:"2026-09-12",
      deadlines:Array.from({length:22},()=>({}))},
    hitl:{schema:"csoai.hitl-companion-state/0.1",
      assessment_scope:{operator_identity:"NOT_VERIFIED",human_presence:"NOT_ESTABLISHED",
        execution_authority:false}},
  };
  return out;
}
function wrapped(data = fixtures()) {
  return Object.fromEntries(Object.entries(data).map(([name,value])=>[
    name,{data:value,sha256:"a".repeat(64),sourceBytes:100,httpStatus:200,
      contentType:name==="feed"?"xml":"json"}
  ]));
}
const directProof = await verifyCorrections(corrections,did);
function mockFetch(url) {
  if (url===PINNED.sourceUrl)
    return new Response(JSON.stringify(corrections), {headers:{"content-type":"application/json"}});
  if (url===PINNED.keyUrl)
    return new Response(JSON.stringify(did), {headers:{"content-type":"application/json"}});
  const found=Object.entries(PUBLIC_SOURCES).find(([,spec])=>spec.url===url);
  if (!found) throw Error("unlisted URL");
  const [name] = found;
  const data=fixtures()[name];
  return new Response(name==="feed"?data:JSON.stringify(data),
    {headers:{"content-type":name==="feed"?"application/rss+xml":"application/json"}});
}
test("Actual signed correction proof can drive a held multi-source acceptance",()=>{
  const x=evaluateReadiness(wrapped(),directProof,now);
  assert.equal(x.status,"HOLD_PUBLIC_RELEASE_AND_PAID_ASSURANCE");
  assert.equal(x.corrections.signatureState,"VERIFIED_PINNED_DID");
  assert.equal(x.root.status,"HOLD_STALE");
  assert.equal(x.feed.status,"HOLD_STALE");
  assert.equal(x.gspc.declaredAxes,34);
  assert.equal(x.gspc.publisherHistoricallyMeasuredAxes,34);
  assert.equal(x.gspc.dailyReportHeldAxisCount,2);
  assert.equal(x.capsules.declaredTotal,10629);
  assert.equal(x.regulation.declaredDeadlineCount,22);
  assert.equal(x.humanAuthority.realAuthenticatedHumanApproval,false);
  assert.equal(x.releases.paidX402AssuranceDelivery,"HOLD");
});
test("Fresh root and feed do not forge a signature, human, compliance or payment",()=>{
  const input=fixtures();
  input.root.as_of="2026-12-05T02:20:00Z";
  input.feed="<rss version=\"2.0\"><channel><item><pubDate>Sat, 05 Dec 2026 02:21:00 GMT</pubDate></item></channel></rss>";
  input.gspc.daily_report_quotation.held_axes={};
  const r=evaluateReadiness(wrapped(input),directProof,now);
  assert.equal(r.root.status,"DATED_WITHIN_LOCAL_FRESHNESS_POLICY_SIGNATURE_UNVERIFIED");
  assert.equal(r.feed.status,"DATED_WITHIN_LOCAL_FRESHNESS_POLICY");
  assert.equal(r.releases.successorRootSigning,"HOLD");
  assert.equal(r.releases.globalRegulatoryComplianceClaim,"HOLD");
  assert.equal(r.releases.autonomousHighRiskActions,"HOLD");
  assert.equal(r.releases.independentThirdPartyAcceptance,"NOT_OBSERVED");
});
test("Freshness uses the exact elapsed time for root and feed", () => {
  const data = fixtures();
  const hour = 3600000;
  data.root.as_of = new Date(now.getTime() - 72 * hour).toISOString();
  const latestFeed = new Date(now.getTime() - 21 * 24 * hour).toUTCString();
  data.feed = `<rss version="2.0"><channel><item><pubDate>${latestFeed}</pubDate></item></channel></rss>`;

  for (const offsetMs of [-1, 0, 1]) {
    const result = evaluateReadiness(wrapped(data), directProof, new Date(now.getTime() + offsetMs));
    assert.equal(result.root.ageHours, 72);
    assert.equal(result.feed.ageDays, 21);
    assert.equal(result.root.status, offsetMs > 0 ? "HOLD_STALE" : "DATED_WITHIN_LOCAL_FRESHNESS_POLICY_SIGNATURE_UNVERIFIED");
    assert.equal(result.feed.status, offsetMs > 0 ? "HOLD_STALE" : "DATED_WITHIN_LOCAL_FRESHNESS_POLICY");
    assert.equal(result.reasons.includes("ROOT_EXCEEDS_EXISTING_72H_POLICY"), offsetMs > 0);
    assert.equal(result.reasons.includes("FEED_EXCEEDS_EXISTING_21D_POLICY"), offsetMs > 0);
    assert.equal(result.status, "HOLD_PUBLIC_RELEASE_AND_PAID_ASSURANCE");
  }
});
test("Freshness preserves the one-minute future clock tolerance", () => {
  const data = fixtures();
  data.root.as_of = new Date(now.getTime() + 60000).toISOString();
  const result = evaluateReadiness(wrapped(data), directProof, now);
  assert.equal(result.root.ageHours, 0);
  assert.equal(result.root.status, "DATED_WITHIN_LOCAL_FRESHNESS_POLICY_SIGNATURE_UNVERIFIED");
  data.root.as_of = new Date(now.getTime() + 60001).toISOString();
  assert.throws(() => evaluateReadiness(wrapped(data), directProof, now), { code: "FUTURE_DATED_SOURCE" });
});
test("Publisher's fake verified-human fields cannot grant execution authority",()=>{
  const input=fixtures();
  input.hitl.assessment_scope={operator_identity:"VERIFIED",human_presence:"ESTABLISHED",execution_authority:true};
  const r=evaluateReadiness(wrapped(input),directProof,now);
  assert.equal(r.humanAuthority.realAuthenticatedHumanApproval,false);
  assert.equal(r.releases.autonomousHighRiskActions,"HOLD");
});
test("New signed correction head is explicitly held, not auto-approved",()=>{
  const changed={...directProof,status:"HOLD_NEW_HEAD_REVIEW_REQUIRED",ed25519Verified:true};
  const r=evaluateReadiness(wrapped(),changed,now);
  assert.equal(r.corrections.signatureState,"HOLD");
  assert.ok(r.reasons.includes("CORRECTION_ATTESTATION_NOT_CURRENTLY_ACCEPTED"));
});
test("All GSPC held axes must exist on the published board",()=>{
  const data=fixtures();
  data.gspc.daily_report_quotation.held_axes["made-up-axis"]="fake";
  assert.throws(()=>evaluateReadiness(wrapped(data),directProof,now),
    {code:"UNKNOWN_HELD_AXIS"});
});
test("Duplicate GSPC axis IDs are rejected",()=>{
  const data=fixtures();
  data.gspc.axes[1].axis=data.gspc.axes[0].axis;
  assert.throws(()=>evaluateReadiness(wrapped(data),directProof,now),
    {code:"DUPLICATE_OR_EMPTY_GSPC_AXIS"});
});
test("No regulation date is an impossible global legal determination",()=>{
  const data=fixtures();
  data.regulation.verified_as_of="2026-12-05";
  const r=evaluateReadiness(wrapped(data),directProof,now);
  assert.equal(r.regulation.applicableJurisdictionsIndependentlyReviewed,false);
  assert.equal(r.releases.globalRegulatoryComplianceClaim,"HOLD");
});
test("Malformed feed with no dated events holds",()=>{
  const data=fixtures(); data.feed="<rss version=\"2.0\"><channel></channel></rss>";
  assert.throws(()=>evaluateReadiness(wrapped(data),directProof,now),
    {code:"FEED_DATES_MISSING"});
});
test("Future root timestamps hold",()=>{
  const data=fixtures(); data.root.as_of="2027-01-01T00:00:00Z";
  assert.throws(()=>evaluateReadiness(wrapped(data),directProof,now),
    {code:"FUTURE_DATED_SOURCE"});
});
test("Wrong source body digest format holds",()=>{
  const x=wrapped();x.root.sha256="something";
  assert.throws(()=>evaluateReadiness(x,directProof,now),
    {code:"UNPINNED_SOURCE_HASH_ROOT"});
});
test("Missing source snapshot holds",()=>{
  const x=wrapped();delete x.gspc;
  assert.throws(()=>evaluateReadiness(x,directProof,now),
    {code:"MISSING_SOURCE_GSPC"});
});
test("Unknown public source URLs cannot be proxied",async()=>{
  await assert.rejects(retrievePublicSource("https://example.com/secret"),{
    code:"PUBLIC_SOURCE_NOT_ALLOWLISTED"});
});
test("HTTP 403 is held rather than silently treated as zero",async()=>{
  await assert.rejects(retrievePublicSource(PUBLIC_SOURCES.root.url,async()=>
    new Response("Forbidden",{status:403,headers:{"content-type":"application/json"}})),{
      code:"PUBLIC_SOURCE_NON_200_ROOT"});
});
test("Public-source redirects are held",async()=>{
  await assert.rejects(retrievePublicSource(PUBLIC_SOURCES.root.url,async()=>
    new Response("",{status:302,headers:{location:"https://example.com",
      "content-type":"application/json"}})),{code:"PUBLIC_SOURCE_NON_200_ROOT"});
});
test("Public-source response is bounded even if content-length absent",async()=>{
  await assert.rejects(retrievePublicSource(PUBLIC_SOURCES.root.url,async()=>
    new Response("x".repeat(120000),{headers:{"content-type":"application/json"}})),{
      code:"PUBLIC_SOURCE_OVERSIZED"});
});
test("Public source read attaches actual SHA-256 of HTTP bytes, not publisher self-report",async()=>{
  const data=fixtures().root;
  const raw=JSON.stringify(data);
  const got=await retrievePublicSource(PUBLIC_SOURCES.root.url,async()=>
    new Response(raw,{headers:{"content-type":"application/json"}}));
  assert.equal(got.data.as_of,data.as_of);
  assert.equal(got.sourceBytes,new TextEncoder().encode(raw).length);
  assert.match(got.sha256,/^[0-9a-f]{64}$/);
  assert.notEqual(got.sha256,"a".repeat(64));
});
test("API route performs fixed source GETs and returns 409 for truthful HOLD",async()=>{
  const calls=[];
  const r=await handleRequest(new Request("https://staging.example/v1/assurance/readiness"),
    async(url, opts)=>{calls.push(url);return mockFetch(url,opts)});
  assert.equal(r.status,409);
  const d=await r.json();
  assert.equal(d.status,"HOLD_PUBLIC_RELEASE_AND_PAID_ASSURANCE");
  assert.equal(d.corrections.signatureState,"VERIFIED_PINNED_DID");
  assert.equal(d.gspc.declaredAxes,34);
  assert.equal(calls.length,8);
  assert.equal(new Set(calls).size,8);
  assert.equal(d.sourceManifest.root.sourceUrl,PUBLIC_SOURCES.root.url);
  assert.equal(d.releases.paidX402AssuranceDelivery,"HOLD");
});
test("Human-readable page uses the same release decision without implying certification",async()=>{
  const r=await handleRequest(new Request("https://staging.example/"),mockFetch);
  const body=await r.text();
  assert.equal(r.status,200);
  assert.match(body,/HOLD_PUBLIC_RELEASE_AND_PAID_ASSURANCE/);
  assert.match(body,/Council of AI/);
  assert.match(body,/12|2 daily-report axes withheld/); // fixture has two held
  assert.doesNotMatch(body,/Signed compliance certificate/);
  assert.equal(r.headers.get("content-type"),"text/html; charset=utf-8");
  assert.match(r.headers.get("content-security-policy"),/default-src 'none'/);
});
test("Public-source outage produces no invented green status",async()=>{
  const r=await handleRequest(new Request("https://staging.example/v1/assurance/readiness"),
    async(url)=>url===PUBLIC_SOURCES.root.url?new Response("not found",{status:404}):mockFetch(url));
  const d=await r.json();
  assert.equal(r.status,503);
  assert.equal(d.status,"HOLD_UPSTREAM_OR_VERIFIER_FAILURE");
  assert.equal(d.paidAssuranceDelivery,"HOLD");
  assert.equal(d.newRootSigning,"HOLD");
});
test("Upstream secret is not leaked into the public error response",async()=>{
  const r=await handleRequest(new Request("https://staging.example/v1/assurance/readiness"),
    async()=>{throw Error("MY_SECRET_PASSWORD");});
  const content=await r.text();
  assert.equal(r.status,503);
  assert.doesNotMatch(content,/MY_SECRET_PASSWORD/);
});
test("HEAD dashboard has no body and does not grant issuance",async()=>{
  const r=await handleRequest(new Request("https://staging.example/",{method:"HEAD"}),mockFetch);
  assert.equal(r.status,200);
  assert.equal(await r.text(),"");
});
