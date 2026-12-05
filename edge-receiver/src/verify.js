/**
 * Independent JS/WebCrypto verifier for a *specific*, legacy Council corrections
 * attestation format. This is not RFC 8785, COSE or an RFC 9943 SCITT Receipt.
 * No private keys, payment actions, model outputs or sensitive data in responses.
 */
export const PINNED = Object.freeze({
  did: "did:web:csoai.org",
  keyId: "did:web:csoai.org#board-attestation-1",
  keyHex: "9367cf59be9cb72bbc9796adf056201ec1c58adfeaa13f83b2c5b754d6c20170",
  historicalHead: "5cd2f75a50c5396076e7eb09bd999e094b1f898fa3f76cf2512a15c660227574",
  historicalDate: "2026-12-01",
  sourceUrl: "https://councilof.ai/api/corrections",
  keyUrl: "https://csoai.org/.well-known/did.json",
});
const excluded = new Set([
  "signature", "signature_state", "signature_check",
  "correction_latency", "note", "fix_requires",
]);
const encoder = new TextEncoder();
const shaPattern = /^[a-f0-9]{64}$/;

export class VerifyError extends Error {
  constructor(code) {
    super(code);
    this.name = "VerifyError";
    this.code = code;
  }
}
function insist(ok, code) {
  if (!ok) throw new VerifyError(code);
}
function isRecord(x) {
  return x !== null && typeof x === "object" && !Array.isArray(x);
}

/** Python json.dumps(sort_keys=True,separators=(',',':'),ensure_ascii=True).
 *  Restricted to JSON-compatible values. Signed-hash parity is independently
 *  enforced against the claimed 32-byte digest; do not use as a general JCS.
 */
function legacyString(s) {
  return JSON.stringify(s).replace(/[\u007f-\uffff]/g,
    c => "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0"));
}
export function legacyCanonical(value) {
  if (value === null) return "null";
  switch (typeof value) {
    case "string": return legacyString(value);
    case "boolean": return value ? "true" : "false";
    case "number":
      insist(Number.isFinite(value), "NONFINITE_NUMBER");
      return JSON.stringify(value);
    case "object":
      if (Array.isArray(value)) return "[" + value.map(legacyCanonical).join(",") + "]";
      insist(isRecord(value), "NON_JSON_OBJECT");
      return "{" + Object.keys(value).sort()
        .map(k => legacyString(k) + ":" + legacyCanonical(value[k])).join(",") + "}";
    default: throw new VerifyError("NON_JSON_VALUE");
  }
}
export function bytesToHex(u8) {
  return [...u8].map(b => b.toString(16).padStart(2, "0")).join("");
}
function hexToBytes(str, expectedLen) {
  insist(typeof str === "string" && /^[0-9a-f]+$/.test(str) &&
         str.length === expectedLen * 2, "INVALID_HEX");
  return Uint8Array.from(str.match(/../g), b => parseInt(b, 16));
}
function b64urlBytes(s) {
  insist(typeof s === "string" && /^[A-Za-z0-9_-]+$/.test(s), "INVALID_JWK_X");
  const raw = atob(s.replace(/-/g, "+").replace(/_/g, "/") +
                   "=".repeat((4 - s.length % 4) % 4));
  return Uint8Array.from(raw, c => c.charCodeAt(0));
}
export async function shaHex(bytes) {
  return bytesToHex(new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)));
}
export async function verifyCorrections(source, didDocument, pinned = PINNED) {
  insist(isRecord(source) && source.schema === "csoai.corrections/0.1", "SOURCE_SCHEMA");
  insist(isRecord(didDocument) && didDocument.id === pinned.did, "DID_IDENTITY");
  insist(Array.isArray(source.corrections) && source.corrections.length > 0, "RECORDS_MISSING");
  const ids = source.corrections.map(e => e?.id);
  insist(ids.every(x => typeof x === "string" && x.length > 0) &&
         new Set(ids).size === ids.length, "DUPLICATE_OR_MISSING_CORRECTION_ID");
  const signed = source.signature, att = signed?.attestation;
  insist(isRecord(signed) && isRecord(att) &&
         att.schema === "csoai.corrections-attestation/0.1" &&
         att.artifact === "csoai.corrections/0.1", "ATTESTATION_SCHEMA");
  insist(signed.did === pinned.keyId, "UNEXPECTED_SIGNER_DID");
  insist(Number.isInteger(att.entries) && att.entries === ids.length &&
         ids.includes(att.latest_entry_id), "CORRECTION_COUNT_OR_HEAD");
  const unsignedWrapper = Object.fromEntries(
    Object.entries(source).filter(([k]) => !excluded.has(k))
  );
  const canonicalBody = encoder.encode(legacyCanonical(unsignedWrapper));
  const contentSha = await shaHex(canonicalBody);
  insist(shaPattern.test(contentSha) && contentSha === att.content_id &&
         contentSha === signed.id &&
         att.ledger_canonical_bytes === canonicalBody.byteLength, "BODY_DIGEST_MISMATCH");
  insist(Array.isArray(didDocument.verificationMethod), "DID_METHODS_MISSING");
  const keys = didDocument.verificationMethod.filter(v => v?.id === pinned.keyId);
  insist(keys.length === 1, "DID_METHOD_NOT_UNIQUE");
  const jwk = keys[0]?.publicKeyJwk;
  insist(isRecord(jwk) && jwk.kty === "OKP" && jwk.crv === "Ed25519",
         "DID_KEY_NOT_ED25519");
  const publishedKey = b64urlBytes(jwk.x);
  insist(publishedKey.length === 32 &&
         bytesToHex(publishedKey) === signed.signer, "SIGNER_KEY_MISMATCH");
  insist(bytesToHex(publishedKey) === pinned.keyHex, "UNAPPROVED_KEY_ROTATION");
  const key = await crypto.subtle.importKey("raw", publishedKey, "Ed25519", false, ["verify"]);
  const sig = hexToBytes(signed.signature, 64);
  const attBytes = encoder.encode(legacyCanonical(att));
  insist(await crypto.subtle.verify("Ed25519", key, sig, attBytes), "SIGNATURE_INVALID");
  const sameHead = contentSha === pinned.historicalHead;
  return {
    schema: "csoai.edge-verification-result/0.1",
    status: sameHead ? "PASS_PINNED_SOURCE_AND_SIGNATURE" : "HOLD_NEW_HEAD_REVIEW_REQUIRED",
    evidenceType: "REAL_PUBLIC_SIGNED_CORRECTIONS_SNAPSHOT",
    correctionCount: ids.length,
    verifiedContentSha256: contentSha,
    attestationSignedAt: att.signed_at,
    signedBodyBytes: canonicalBody.byteLength,
    issuerDid: signed.did,
    issuerPublicKeyPinned: true,
    ed25519Verified: true,
    sourceHeadChangedFromPinnedHistory: !sameHead,
    independentOperatorVerified: false,
    longitudinalAppendOnlyProven: false,
    scittRfc9943ReceiptVerified: false,
    humanApproval: "NOT_ASSESSED",
    newRootCeremony: "NOT_PERFORMED",
    downstreamCapsuleAccepted: false,
    x402Payment: "NOT_ATTEMPTED",
    unsignedFields: [...excluded],
    limitations: [
      "Valid issuer signature does not prove truth, completeness or legal compliance",
      "A new signed head requires source-change/human review and consistency evidence",
      "The API issuer and this verifier are both controlled by Council-associated accounts",
      "Source signing is not a SCITT transparency receipt or outside-party acceptance",
    ],
  };
}
