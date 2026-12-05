import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {verifyReview} from './review.mjs';
import {workPackets,gates} from './work-packets.mjs';
import {sha} from './reconcile.mjs';
import worker from './index.mjs';
const read=path=>JSON.parse(readFileSync(new URL('../evidence/'+path,import.meta.url)));
const o=read('review-20261204/cloudflare-0545.json'),p=read('memory-20261204/cloudflare-0530.json');
test('real 27-case ledger routes one work packet per case with specialist role and controls',()=>{
 const l=verifyReview(o,p),x=workPackets(o,l);
 assert.equal(x.work_count,27);assert.equal(new Set(x.rows.map(r=>r.work_id)).size,27);
 assert.ok(x.rows.every(r=>r.authority==='NONE'&&r.can_execute===false));
 const a=x.rows.find(r=>r.report_id==='axis/effect-binding');assert.ok(a.required_negative_controls.length>0&&a.required_evidence.length>0);
 const s=x.rows.find(r=>r.report_id==='adapter/self_parity');assert.ok(s.related_existing_sources.some(v=>v.endsWith('scripts/self-parity/self_parity.py')));
 assert.equal(x.rows.find(r=>r.report_id==='index/capsules').priority,'P0');
 assert.equal(x.gates.length,14);assert.ok(gates.indexOf('admission_decision')<gates.indexOf('publish'));
});
test('work packets reject mismatched slot or promoted authority',()=>{
 const l=verifyReview(o,p);assert.throws(()=>workPackets(o,{...l,slot:1}),/WORK_SCOPE/);assert.throws(()=>workPackets(o,{...l,production_authority:true}),/WORK_SCOPE/);
});
test('work API rejects writes and binds exact predecessor',async()=>{
 const row=x=>{const body=JSON.stringify(x);return {body,body_sha256:sha(body),slot:x.slot,state:x.state,observed_at:x.observed_at,trigger_kind:x.trigger_kind,predecessor_sha256:x.predecessor_sha256}};
 const head=row(o),prior=row(p);assert.equal(head.predecessor_sha256,prior.body_sha256);
 const DB={prepare(sql){return {bind(){return this},first:async()=>sql.includes('slot<?')?prior:head}}};
 const call=method=>worker.fetch(new Request('https://example.test/api/review/'+o.slot+'/work',{method}),{DB});
 let r=await call('GET');assert.equal(r.status,200);assert.equal((await r.json()).work.work_count,27);
 assert.equal((await call('POST')).status,405);prior.body+=' ';assert.equal((await call('GET')).status,503);
});
