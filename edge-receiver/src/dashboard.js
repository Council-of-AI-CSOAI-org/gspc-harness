/** Human-facing status derived from the same fail-closed machine receipt. No
 *  third-party JS, trackers, keys, raw correction text or dynamic HTML content.
 */
function escapeHtml(value) {
  return String(value ?? "—").replace(/[&<>"']/g,
    c => ({ "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;" })[c]);
}
const css = [
":root{font-family:system-ui,-apple-system,sans-serif;background:#f7faf8;color:#172e23}",
"*{box-sizing:border-box}body{margin:0}",
"main{max-width:1080px;margin:auto;padding:36px 24px 90px}",
"nav{background:white;border-bottom:1px solid #dce8df}",
".bar{max-width:1080px;margin:auto;padding:17px 24px;display:flex;justify-content:space-between;align-items:center;gap:16px}",
".brand{font-weight:800;font-size:16px}.mark{background:#1d7853;color:white;padding:8px;border-radius:8px;margin-right:8px}",
".pill{border-radius:100px;border:1px solid #bed5c7;background:#eff7f0;font-size:12px;padding:7px 12px;font-weight:700}",
"h1{font-size:clamp(30px,5vw,48px);line-height:1.13;letter-spacing:-.04em;max-width:720px;margin:18px 0}",
"h2{font-size:21px;margin:34px 0 16px;letter-spacing:-.025em}",
".lead{font-size:17px;line-height:1.65;color:#4a6355;max-width:790px}",
".muted{font-size:13px;color:#567061}.intro{margin:18px 0 28px}",
".panel,.card{background:#fff;border:1px solid #dae7df;border-radius:13px}",
".panel{padding:23px;margin:24px 0}.warning{border-left:4px solid #a87c29}",
".grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:13px}",
".card{padding:20px;min-height:166px;border-top:3px solid #b58438}",
".card.good{border-top-color:#1f885d}",
".label{font-size:13px;color:#5a7064;font-weight:700}.value{font-size:23px;font-weight:790;margin:13px 0;overflow-wrap:anywhere}",
".card p{color:#526b5b;font-size:13px;line-height:1.5;margin:0}",
".reason{padding:12px 0;border-top:1px solid #e4eee7;color:#355041;font-size:14px}",
".reason:before{content:'●';color:#a87c29;font-size:11px;margin-right:12px}",
"a{color:#146a48;text-underline-offset:3px;overflow-wrap:anywhere}",
".links{display:flex;flex-wrap:wrap;gap:18px}",
"footer{margin-top:34px;border-top:1px solid #dae7df;padding-top:20px;font-size:13px;line-height:1.6;color:#577064}",
"@media(max-width:780px){.grid{grid-template-columns:1fr 1fr}}",
"@media(max-width:520px){.grid{grid-template-columns:1fr}}",
].join("");
function card(title, value, note, good = false) {
  return '<article class="card'+(good?' good':'')+'"><div class="label">'+
    escapeHtml(title)+'</div><div class="value">'+escapeHtml(value)+
    '</div><p>'+escapeHtml(note)+'</p></article>';
}
function shell(title, body) {
  return '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="color-scheme" content="light"><title>'+
    escapeHtml(title)+'</title><style>'+css+'</style></head><body><nav><div class="bar"><div class="brand"><span class="mark">C</span>Council of AI · Evidence</div><span class="pill">STAGING · READ ONLY</span></div></nav><main>'+body+'</main></body></html>';
}
export function renderReadinessHtml(d) {
  const reason = Array.isArray(d.reasons)?d.reasons:[];
  const signatureOk = d.corrections?.signatureState === "VERIFIED_PINNED_DID";
  const cards = [
    card("Correction attestation",signatureOk?"VERIFIED":"HOLD",
      "Ed25519 over 97 published corrections. Not an append-only history witness.",signatureOk),
    card("Public root",d.root?.status==="HOLD_STALE"?"STALE":"NOT RELEASE-CLEARED",
      d.root?.ageHours+" hours old; 72-hour internal freshness policy."),
    card("Public feed",d.feed?.status==="HOLD_STALE"?"STALE":"DATED",
      d.feed?.ageDays+" days since latest RSS event; 21-day internal policy."),
    card("GSPC published axes",d.gspc?.declaredAxes,
      d.gspc?.dailyReportHeldAxisCount+" daily-report axes withheld; no new model evaluations in this check."),
    card("Capsules (publisher-reported)",d.capsules?.declaredTotal,
      "Historical index count, not a fresh independently approved root."),
    card("Qualified human authorisation","NOT VERIFIED",
      "The HITL status does not authenticate a human or grant execution authority.")
  ].join("");
  return shell("Council Evidence Readiness | Staging",
    '<div class="muted">SOURCE-BOUND EVIDENCE STATUS · '+escapeHtml(d.observedAt)+'</div>'+
    '<h1>Know what is verified. Know what is held.</h1>'+
    '<p class="lead intro">The common evidence acceptance view for GSPC, source integrity, claim maintenance, human review and verification. This service does not certify AI safety or global regulatory compliance.</p>'+
    '<section class="panel warning" role="status"><div class="label">PUBLIC RELEASE DECISION</div><div class="value">'+escapeHtml(d.status)+'</div><p>Read-only verification works; this view does not authorise new roots, high-risk actions or x402 paid evidence.</p></section>'+
    '<h2>Observed source states</h2><section class="grid">'+cards+'</section>'+
    '<h2>Why release is held</h2><section class="panel">'+reason.map(x=>'<div class="reason">'+escapeHtml(x.replaceAll("_"," "))+'</div>').join("")+'</section>'+
    '<h2>Reproduce the evidence</h2><div class="links">'+
    '<a href="/v1/assurance/readiness">Machine-readable result</a>'+
    '<a href="/v1/verify/corrections">Verify the signed corrections</a>'+
    '<a href="https://github.com/Council-of-AI-CSOAI-org/gspc-harness/tree/main/edge-receiver">Open-source verifier</a></div>'+
    '<footer>The 72h root and 21d feed policies are Council operating rules, not statutory deadlines. Historical axis counts are not new model measurements. An authentic signature does not establish source truth, qualified human approval, externally witnessed append-only history or an x402 settlement. This staging service is Council-operated.</footer>');
}
export function renderUnavailableHtml(code) {
  return shell("Council evidence on hold",
    '<h1>Evidence unavailable — hold</h1><p class="lead">A source or verification gate failed. No signing, model-score quotation, high-risk action or paid evidence delivery is authorised.</p><div class="panel">'+escapeHtml(code)+'</div><a href="/v1/health">Check service liveness</a>');
}
