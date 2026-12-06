/** Source-scoped public assurance status for Council products.
 *  Read-only publisher state interpretation, not a root/COSE verifier,
 *  human mandate, clinical validation, sale permission or legal opinion.
 */
import { VerifyError } from "./verify.js";

export const PUBLIC_SOURCES = Object.freeze({
  root: { url: "https://councilof.ai/root.json", maxBytes: 100000, type: "json" },
  feed: { url: "https://councilof.ai/api/feed.xml", maxBytes: 100000, type: "xml" },
  capsules: { url: "https://councilof.ai/measurement-capsules/v0.2/index.json", maxBytes: 150000, type: "json" },
  gspc: { url: "https://councilof.ai/api/gspc", maxBytes: 500000, type: "json" },
  regulation: { url: "https://councilof.ai/api/regulation", maxBytes: 80000, type: "json" },
  hitl: { url: "https://councilof.ai/api/hitl", maxBytes: 100000, type: "json" },
});
const HOUR = 3600000, DAY = 24 * HOUR;
const SCHEMA = "csoai.public-evidence-acceptance/0.1";
function object(x) { return x !== null && typeof x === "object" && !Array.isArray(x); }
function assert(ok, code) { if (!ok) throw new VerifyError(code); }
function timestamp(s) {
  assert(typeof s === "string" && /^\d{4}-\d\d-\d\d/.test(s), "UNPINNED_SOURCE_DATE");
  const t = Date.parse(s);
  assert(Number.isFinite(t), "INVALID_SOURCE_DATE");
  return t;
}
function ageMs(value, now) {
  const delta = now - timestamp(value);
  assert(delta >= -60000, "FUTURE_DATED_SOURCE");
  return Math.max(0, delta);
}
function displayAge(ms, unit) { return Number((ms / unit).toFixed(2)); }
function checkEntry(source, key, contentType) {
  assert(object(source) && object(source.data) || key === "feed" && typeof source?.data === "string", "MISSING_SOURCE_"+key.toUpperCase());
  assert(source.httpStatus === 200, "UNACCEPTED_SOURCE_HTTP_"+key.toUpperCase());
  assert(typeof source.sha256 === "string" && /^[a-f0-9]{64}$/.test(source.sha256), "UNPINNED_SOURCE_HASH_"+key.toUpperCase());
  assert(Number.isInteger(source.sourceBytes) && source.sourceBytes > 0, "MISSING_SOURCE_BYTES_"+key.toUpperCase());
  assert(source.contentType === contentType, "UNEXPECTED_SOURCE_TYPE_"+key.toUpperCase());
  return source.data;
}
function feedDates(xml) {
  assert(typeof xml === "string" && xml.includes("<rss ") && xml.includes("<channel>"), "FEED_FORMAT");
  const dates = [...xml.matchAll(/<pubDate>([^<]+)<\/pubDate>/g)].map(m => Date.parse(m[1]));
  assert(dates.length > 0 && dates.every(Number.isFinite), "FEED_DATES_MISSING");
  return { max: Math.max(...dates), count: dates.length };
}
/** Caller supplies complete, independently hashed HTTP-source snapshots, the
 *  already independently verified Council corrections/DID result and a time.
 */
export function evaluateReadiness(inputs, corrections, now = new Date()) {
  assert(Number.isFinite(now.getTime()), "UNPINNED_CLOCK");
  assert(object(inputs), "SOURCES_MISSING");
  assert(object(corrections) && typeof corrections.status === "string", "CRYPTOGRAPHIC_PROOF_MISSING");
  const at = now.getTime();
  const root = checkEntry(inputs.root, "root", "json");
  const feed = checkEntry(inputs.feed, "feed", "xml");
  const capsule = checkEntry(inputs.capsules, "capsules", "json");
  const gspc = checkEntry(inputs.gspc, "gspc", "json");
  const regulation = checkEntry(inputs.regulation, "regulation", "json");
  const hitl = checkEntry(inputs.hitl, "hitl", "json");
  assert(root.schema === "https://councilof.ai/schema/public-root-v1.json" &&
         typeof root.merkle_root === "string" && /^[a-f0-9]{64}$/.test(root.merkle_root) &&
         Number.isInteger(root.card_count) && root.card_count >= 0, "ROOT_SCHEMA");
  assert(capsule.schema === "csoai.measurement-capsule-index/0.3" &&
         Number.isInteger(capsule.n_capsules_total) && capsule.n_capsules_total >= 0 &&
         Array.isArray(capsule.batches), "CAPSULE_INDEX_SCHEMA");
  assert(gspc.schema === "csoai.gspc-axes/0.5" && Array.isArray(gspc.axes) &&
         gspc.axes.length > 0 && object(gspc.daily_report_quotation) &&
         object(gspc.daily_report_quotation.held_axes), "GSPC_SCHEMA");
  const axisNames = gspc.axes.map(x => x?.axis);
  assert(axisNames.every(x => typeof x === "string" && x.length > 0) &&
         new Set(axisNames).size === axisNames.length, "DUPLICATE_OR_EMPTY_GSPC_AXIS");
  const heldAxes = Object.keys(gspc.daily_report_quotation.held_axes).sort();
  assert(heldAxes.every(x => axisNames.includes(x)), "UNKNOWN_HELD_AXIS");
  assert(regulation.schema === "csoai.regulation-deadlines/0.1" &&
         typeof regulation.verified_as_of === "string" &&
         Array.isArray(regulation.deadlines), "REGULATORY_SOURCE_SCHEMA");
  assert(hitl.schema === "csoai.hitl-companion-state/0.1" &&
         object(hitl.assessment_scope), "HITL_SOURCE_SCHEMA");
  const rootAgeMs = ageMs(root.as_of, at);
  const feedInfo = feedDates(feed);
  const latestFeed = new Date(feedInfo.max).toISOString();
  const feedAgeMs = ageMs(latestFeed, at);
  const capsuleAgeMs = ageMs(capsule.as_of, at);
  const regulationAgeMs = ageMs(regulation.verified_as_of, at);
  // The stated internal policy applies to exact elapsed time, before display rounding.
  const rootFresh = rootAgeMs <= 72 * HOUR;
  const feedFresh = feedAgeMs <= 21 * DAY;
  const correctionPinned = corrections.status === "PASS_PINNED_SOURCE_AND_SIGNATURE" &&
                           corrections.ed25519Verified === true &&
                           corrections.issuerPublicKeyPinned === true;
  const reasons = [];
  if (!rootFresh) reasons.push("ROOT_EXCEEDS_EXISTING_72H_POLICY");
  if (!feedFresh) reasons.push("FEED_EXCEEDS_EXISTING_21D_POLICY");
  if (!correctionPinned) reasons.push("CORRECTION_ATTESTATION_NOT_CURRENTLY_ACCEPTED");
  if (heldAxes.length) reasons.push("GSPC_DAILY_QUOTATION_WITHHOLDS_"+heldAxes.length+"_AXES");
  // The publicly reported HITL API explicitly does not establish real identity.
  if (hitl.assessment_scope.operator_identity !== "VERIFIED" ||
      hitl.assessment_scope.human_presence !== "ESTABLISHED" ||
      hitl.assessment_scope.execution_authority !== true) {
    reasons.push("HUMAN_AUTHORITY_NOT_ESTABLISHED");
  }
  // These cannot be inferred from the read-only public sources or the current
  // Council issuer's own proof even if their JSON says everything is healthy.
  reasons.push("NEW_ROOT_INDEPENDENT_SIGNATURE_NOT_CHECKED");
  reasons.push("CURRENT_MODEL_AND_REGULATORY_APPLICABILITY_NOT_PROVEN");
  reasons.push("RECIPIENT_ACCEPTANCE_AND_X402_SETTLEMENT_NOT_OBSERVED");
  const sources = Object.fromEntries(
    Object.entries(PUBLIC_SOURCES).map(([key,spec]) => [key,{
      sourceUrl: spec.url,
      observedBodySha256: inputs[key].sha256,
      fetchedBytes: inputs[key].sourceBytes,
      httpStatus: inputs[key].httpStatus,
    }])
  );
  return {
    schema: SCHEMA,
    observedAt: now.toISOString(),
    status: "HOLD_PUBLIC_RELEASE_AND_PAID_ASSURANCE",
    sourceTrust: "PUBLIC_PROVIDER_OBSERVATIONS_WITH_EXPLICIT_LIMITS",
    releases: {
      publicReadOnlyEvidenceStatus: "AVAILABLE_NOT_CERTIFICATION",
      correctionsAttestation: correctionPinned ? "PASS_PINNED_DID_SIGNATURE" : "HOLD",
      newMeasurementCapsuleIssuance: "HOLD",
      successorRootSigning: "HOLD",
      current34AxisPerformanceClaim: "HOLD",
      globalRegulatoryComplianceClaim: "HOLD",
      autonomousHighRiskActions: "HOLD",
      paidX402AssuranceDelivery: "HOLD",
      independentThirdPartyAcceptance: "NOT_OBSERVED",
    },
    root: {
      asOf: root.as_of, ageHours: displayAge(rootAgeMs, HOUR), freshnessPolicyHours: 72,
      status: rootFresh ? "DATED_WITHIN_LOCAL_FRESHNESS_POLICY_SIGNATURE_UNVERIFIED" : "HOLD_STALE",
      declaredCardCount: root.card_count,
      merkleRoot: root.merkle_root,
      rootSignatureIndependentlyVerified: false,
    },
    feed: {
      latestEntryAt: latestFeed, observedItemsWithDates: feedInfo.count,
      ageDays: displayAge(feedAgeMs, DAY), freshnessPolicyDays: 21,
      status: feedFresh ? "DATED_WITHIN_LOCAL_FRESHNESS_POLICY" : "HOLD_STALE",
      transport: "PUBLIC_RSS_READ_ONLY",
    },
    capsules: {
      indexAsOf: capsule.as_of, ageDays: displayAge(capsuleAgeMs, DAY),
      declaredTotal: capsule.n_capsules_total,
      declaredBatchCount: capsule.batches.length,
      capsuleIssuerAndMerkleInclusionIndependentlyVerified: false,
      status: "PUBLISHED_METADATA_NOT_PRODUCTION_SIGNOFF",
    },
    gspc: {
      declaredAxes: gspc.axes.length,
      publisherHistoricallyMeasuredAxes: gspc.axes.filter(x => x.status === "MEASURED").length,
      dailyReportHeldAxisCount: heldAxes.length,
      dailyReportHeldAxes: heldAxes,
      dailyReportPolicyAsOf: gspc.daily_report_quotation.policy_as_of || null,
      allCurrentModelsRerunByThisService: false,
      status: heldAxes.length ? "HOLD_DAILY_REPORT_REQUIRES_CORRECTION_REVIEW" : "PUBLISHED_AXES_NO_NEW_RERUN",
    },
    regulation: {
      publisherVerifiedAsOf: regulation.verified_as_of,
      ageDays: displayAge(regulationAgeMs, DAY),
      declaredDeadlineCount: regulation.deadlines.length,
      applicableJurisdictionsIndependentlyReviewed: false,
      status: "DATED_PUBLISHER_SOURCE_NOT_GLOBAL_COMPLIANCE",
    },
    humanAuthority: {
      issuerPublicStatus: hitl.assessment_scope.operator_identity || "UNKNOWN",
      humanPresence: hitl.assessment_scope.human_presence || "UNKNOWN",
      realAuthenticatedHumanApproval: false,
      executionAuthorityGranted: false,
      status: "HOLD_IDENTITY_AND_MANDATE_UNVERIFIED",
    },
    corrections: {
      verifiedContentSha256: corrections.verifiedContentSha256,
      correctionCount: corrections.correctionCount,
      signatureState: correctionPinned ? "VERIFIED_PINNED_DID" : "HOLD",
      selfReportedValidityNotUsedAsProof: true,
      appendOnlyHistoryExternallyWitnessed: false,
      rootCeremonyPerformedByThisService: false,
    },
    sourceManifest: sources,
    reasons,
    limitations: [
      "This product exposes scoped evidence state; it cannot grant issuer or human authority",
      "A publisher's root/index/axis counts are not independently verified benchmarks or regulatory coverage",
      "Signed corrections authenticity is distinct from a witnessed append-only correction chain",
      "Free source verification and public data access do not demonstrate paid membership or x402 settlement",
      "Root and feed freshness use the existing local 72-hour and 21-day policies, not statutory deadlines",
    ],
  };
}
