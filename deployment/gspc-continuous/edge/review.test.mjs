import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {buildReports,reportHash} from './reports.mjs';
import {buildMemory} from './memory.mjs';
import {buildReview,attachReview,verifyReview,validateLedger} from './review.mjs';
import {sha} from './reconcile.mjs';
import worker from './index.mjs';
const dir=new URL('../evidence/memory-20261204/',import.meta.url);
const A=JSON.parse(readFileSync(new URL('cloudflare-0530.json',dir),'utf8'));
const B=JSON.parse(readFileSync(new URL('current.json',dir),'utf8'));
const copy=v=>JSON.parse(JSON.stringify(v));
function prepared(o,p){
 delete o.review_ledger;delete o.review_status;delete o.memory_manifest;delete o.memory_status;
 o.report_manifest=buildReports(o).manifest;
 const m=buildMemory(o,p);o.memory_manifest=m.manifest;o.memory_status='COMMITTED';
 return attachReview(o,p,m);
}
function next(p,mutate=()=>{}){
 const o=copy(p);o.slot=p.slot+1;o.predecessor_sha256=sha(JSON.stringify(p));mutate(o);
 return prepared(o,p);
}
function row(o){const body=JSON.stringify(o);return {body,body_sha256:sha(body),slot:o.slot,state:o.state,observed_at:o.observed_at,trigger_kind:o.trigger_kind,predecessor_sha256:o.predecessor_sha256}}
test('actual committed public receipt creates 26 durable cases, no invented authority',()=>{
 const a=prepared(copy(A),B);
 assert.equal(a.review_status,'COMMITTED');assert.equal(a.review_ledger.open_cases,26);assert.equal(a.review_ledger.active_cases,26);
 assert.equal(a.review_ledger.production_authority,false);assert.ok(a.review_ledger.cases.every(c=>c.state==='PENDING_QUALIFIED_REVIEW'));
 assert.equal(verifyReview(a,B).ledger_sha256,a.review_ledger.ledger_sha256);
});
test('quiet cycle does not close a new change-triggered case',()=>{
 const a=prepared(copy(A),B);
 const p=next(a,o=>{o.sources.did.sha256='1'.repeat(64)});
 assert.equal(p.review_ledger.open_cases,48);
 const q=next(p);
 assert.equal(q.review_ledger.open_cases,48);assert.equal(q.review_ledger.active_cases,26);assert.equal(q.review_ledger.quiet_pending_cases,22);
 assert.ok(q.review_ledger.cases.every(c=>c.case_id===p.review_ledger.cases.find(x=>x.report_id===c.report_id).case_id));
 assert.equal(q.review_ledger.previous_ledger_sha256,p.review_ledger.ledger_sha256);
});
test('recovery does not close the original hold',()=>{
 const a=prepared(copy(A),B);
 const p=next(a,o=>{const x=o.axes.find(v=>v.quotation==='QUOTE_HELD');x.quotation='NO_LISTED_HOLD';x.correction=null});
 const q=next(p);
 assert.equal(q.review_ledger.open_cases,a.review_ledger.open_cases);
 assert.ok(q.review_ledger.quiet_pending_cases>=1);
});
test('missing memory preserves past cases and opens explicit failure case',()=>{
 const a=prepared(copy(A),B),p=copy(a);p.slot++;p.memory_status='HOLD_MEMORY_COMPUTATION_FAILED';delete p.memory_manifest;
 attachReview(p,a,null);assert.equal(p.review_status,'COMMITTED');assert.equal(p.review_ledger.open_cases,27);assert.equal(p.review_ledger.unobservable_pending_cases,26);
 assert.equal(p.review_ledger.cases.find(c=>c.report_id==='system/memory').signal_state,'ACTIVE');
});
test('failed predecessor ledger cannot be silently reset',()=>{
 const a=prepared(copy(A),B);a.review_status='HOLD_REVIEW_LEDGER_FAILED';delete a.review_ledger;
 const p=copy(a);p.slot++;attachReview(p,a,null);assert.equal(p.review_status,'HOLD_REVIEW_LEDGER_FAILED');assert.equal(p.review_ledger,undefined);
});
test('tampered case, counter or prior ledger is rejected',()=>{
 const a=prepared(copy(A),B);
 for(const f of [x=>x.cases.pop(),x=>x.cases[0].state='CLOSED',x=>x.cases[0].active_observations=999,x=>x.ledger_sha256='0'.repeat(64)]){
  const x=copy(a.review_ledger);f(x);assert.throws(()=>validateLedger(x,a.slot));
 }
 const p=next(a),x=copy(p);x.review_ledger.cases.pop();assert.throws(()=>verifyReview(x,a));
});
test('fake closure with recomputed ledger digest still fails transition replay',()=>{
 const a=prepared(copy(A),B),p=next(a),x=copy(p);x.review_ledger.cases.pop();x.review_ledger.open_cases--;x.review_ledger.active_cases--;const {ledger_sha256,...body}=x.review_ledger;x.review_ledger.ledger_sha256=reportHash(body);
 assert.throws(()=>verifyReview(x,a),/REVIEW_LEDGER_REPLAY_MISMATCH/);
});
test('read API validates predecessor and rejects writes, exposes stable case ledger',async()=>{
 const prior=row(B),a=copy(A);a.predecessor_sha256=prior.body_sha256;prepared(a,B);const head=row(a);
 const DB={prepare(sql){return {bind(){return this},first:async()=>sql.includes('slot<?')?prior:head}}};
 const get=(suffix='',method='GET')=>worker.fetch(new Request('https://example.test/api/review/'+a.slot+suffix,{method}),{DB});
 let r=await get();assert.equal(r.status,200);assert.equal((await r.json()).ledger.open_cases,26);
 r=await get('/report.md');assert.equal(r.status,200);assert.match(await r.text(),/quiet signal is not a resolved case/);
 assert.equal((await get('','POST')).status,405);
 prior.body+=' ';assert.equal((await get()).status,503);
});
