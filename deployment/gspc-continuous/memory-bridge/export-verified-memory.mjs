// Offline bridge: only receipt-verified report projections and review identities.
// No authority, model inference, network, signing or case closure.
import {readFileSync,writeFileSync} from 'node:fs';
import {sha} from '../edge/reconcile.mjs';
import {verifyMemory} from '../edge/memory.mjs';
import {verifyReview} from '../edge/review.mjs';
import {verifyReportSet,canonicalReport} from '../edge/reports.mjs';
import assert from 'node:assert/strict';
const args=process.argv.slice(2);
assert.ok(args.length>=4&&args.length<=26,'output, predecessor, at least two receipts');
const out=args.shift();
const raw=args.map(p=>readFileSync(p,'utf8')),docs=raw.map(JSON.parse),cycles=[];
for(let i=1;i<docs.length;i++){
 const o=docs[i],p=docs[i-1];
 assert.equal(o.slot,p.slot+1);
 assert.equal(o.predecessor_sha256,sha(raw[i-1]));
 assert.equal(o.execution_authority,false);
 assert.equal(o.production_release_authority,false);
 assert.equal(verifyReportSet(o).binding,'COMMITTED_IN_OBSERVATION_RECEIPT');
 const m=verifyMemory(o,p),l=verifyReview(o,p);
 assert.equal(m.binding,'COMMITTED_IN_OBSERVATION_RECEIPT');
 assert.equal(m.manifest.tree_size,48);
 const c={slot:o.slot,receipt_sha256:sha(raw[i]),previous_receipt_sha256:sha(raw[i-1]),
  memory_checkpoint_sha256:m.manifest.checkpoint_sha256,review_ledger_sha256:l.ledger_sha256,
  sources:m.sources.map(s=>({source:s.source,state:s.state,scope:s.current.scope,digest:s.current.digest,observed:s.current.state==='OBSERVED'})),
  recheck_count:m.manifest.recheck_count,review_open:l.open_cases,
  cases:l.cases.map(x=>({report_id:x.report_id,case_id:x.case_id,state:x.state,signal_state:x.signal_state})),
  entries:m.entries.map(e=>({id:e.id,dependencies:e.dependencies,observation_digest:e.observation_digest,appraisal_digest:e.appraisal_digest,recheck:e.admission.recheck,admission:e.admission.state}))};
 assert.ok(c.entries.every(x=>x.admission==='HOLD_NO_AUTHORITY'));
 assert.equal(c.entries.filter(x=>x.recheck).length,c.recheck_count);
 cycles.push(c);
}
const result={schema:'csoai.protective-reactive-bridge-input/0.1',scope:'VERIFIED_ARCHIVED_REPORT_PROJECTIONS_NOT_COMPLETE_PRODUCER_DAG',cycles,production_authority:false};
const body=canonicalReport(result)+'\n';
writeFileSync(out,body,{flag:'wx'});
console.log(JSON.stringify({cycles:cycles.map(c=>({slot:c.slot,entries:c.entries.length,recheck:c.recheck_count,review:c.review_open})),sha256:sha(body)},null,2));
