import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {buildMemory,verifyMemory} from './memory.mjs';
import {buildReports} from './reports.mjs';
import {sha} from './reconcile.mjs';
import worker from './index.mjs';
const base=new URL('../evidence/memory-20261204/',import.meta.url);
const rawA=readFileSync(new URL('current.json',base),'utf8'),rawB=readFileSync(new URL('prior.json',base),'utf8');
const A=JSON.parse(rawA),B=JSON.parse(rawB);
const clone=v=>JSON.parse(JSON.stringify(v));
function seal(o){delete o.memory_manifest;delete o.memory_status;o.report_manifest=buildReports(o).manifest;return o}
function change(fn){const a=clone(A);fn(a);return seal(a)}
function row(o){const body=JSON.stringify(o);return {body,body_sha256:sha(body),slot:o.slot,state:o.state,observed_at:o.observed_at,trigger_kind:o.trigger_kind,predecessor_sha256:o.predecessor_sha256}}
test('actual adjacent public receipts replay all 48 reports; wrapper drift alone is quiet',()=>{
 assert.equal(sha(rawB),A.predecessor_sha256);
 const s=buildMemory(A,B);assert.equal(s.manifest.tree_size,48);
 assert.equal(s.manifest.continuity,'ADJACENT_RECEIPTS');
 assert.equal(s.manifest.observation_changes,0);assert.equal(s.manifest.appraisal_changes,0);
 assert.equal(s.manifest.recheck_count,0);
 assert.ok(s.manifest.existing_review_count>=24);
 assert.ok(s.entries.every(x=>x.admission.state==='HOLD_NO_AUTHORITY'));
 assert.equal(s.sources.find(x=>x.source==='corrections').state,'UNCHANGED');
 assert.equal(s.sources.find(x=>x.source==='corrections').raw_changed,true);
});
test('single local appraisal mutation preserves observation root and routes the axis and its aggregate summary',()=>{
 const a=change(o=>{o.axes[0].quotation='HOLD_SCOPE_UNKNOWN'});
 const prior=buildMemory(A,B),s=buildMemory(a,B);
 assert.equal(s.manifest.roots.observation,prior.manifest.roots.observation);
 assert.notEqual(s.manifest.roots.appraisal,prior.manifest.roots.appraisal);
 assert.equal(s.manifest.recheck_count,2);
 assert.equal(s.manifest.appraisal_changes,2);
 assert.deepEqual(s.entries.filter(x=>x.admission.recheck).map(x=>x.id).sort(),["axis/"+a.axes[0].axis,"summary"].sort());
});
test('verified correction digest change conservatively rechecks all 34 axis reports and summary',()=>{
 const a=change(o=>{o.sources.corrections.stable_sha256='a'.repeat(64);o.sources.corrections.sha256='b'.repeat(64)});
 const s=buildMemory(a,B);assert.equal(s.manifest.recheck_count,35);
 assert.ok(s.entries.filter(x=>x.admission.recheck).every(x=>x.kind==='axis'||x.kind==='summary'));
});
test('index change affects 12 adapters, index and summary, not unrelated projection',()=>{
 const a=change(o=>{o.sources.index.sha256='a'.repeat(64)});
 const s=buildMemory(a,B);assert.equal(s.manifest.recheck_count,14);
 assert.ok(s.entries.filter(x=>x.admission.recheck).every(x=>['adapter','index','summary'].includes(x.kind)));
});
test('DID drift invalidates all report dependencies',()=>{
 const a=change(o=>{o.sources.did.sha256='a'.repeat(64)});assert.equal(buildMemory(a,B).manifest.recheck_count,48);
});
test('integrity loss is a global hold and recovery is not automatic authorisation',()=>{
 const a=change(o=>{o.integrity.board=false;o.sources.board.state='UNOBSERVABLE';o.axes=[];o.board=null;o.state='SOURCE_UNOBSERVABLE'});
 const s=buildMemory(a,B);assert.equal(s.manifest.recheck_count,48);
 assert.ok(s.entries.every(x=>x.admission.state==='HOLD_NO_AUTHORITY'));
 const recovered=change(o=>{o.slot=a.slot+1;o.predecessor_sha256=sha(JSON.stringify(a))});
 const r=buildMemory(recovered,a);assert.equal(r.sources.find(x=>x.source==='board').state,'RECOVERED_RECHECK_REQUIRED');
 assert.ok(r.entries.every(x=>x.admission.state==='HOLD_NO_AUTHORITY'));
});
test('missing slot requires full revalidation',()=>{const a=change(o=>{o.slot=B.slot+2});assert.equal(buildMemory(a,B).manifest.recheck_count,48)});
test('source digest method migration requires review, not equivalence',()=>{
 const a=change(o=>{delete o.sources.corrections.stable_sha256;delete o.sources.corrections.stable_scope});
 assert.equal(buildMemory(a,B).sources.find(x=>x.source==='corrections').state,'SCOPE_CHANGED');
 assert.equal(buildMemory(a,B).manifest.recheck_count,35);
});
test('replayed memory must exactly match the stored commitment',()=>{
 const a=clone(A);a.memory_manifest=buildMemory(a,B).manifest;
 assert.equal(verifyMemory(a,B).binding,'COMMITTED_IN_OBSERVATION_RECEIPT');
 a.memory_manifest.roots.observation='0'.repeat(64);assert.throws(()=>verifyMemory(a,B),/MEMORY_MANIFEST_MISMATCH/);
});
test('unbound report, altered report or promoted authority fails closed',()=>{
 const a=clone(A);delete a.report_manifest;assert.throws(()=>buildMemory(a,B),/UNBOUND_REPORTS/);
 const b=clone(A);b.report_manifest.root_sha256='0'.repeat(64);assert.throws(()=>buildMemory(b,B),/REPORT_MANIFEST_MISMATCH/);
 const c=clone(A);c.production_release_authority=true;assert.throws(()=>buildMemory(c,B),/AUTHORITY/);
});
test('API checks actual predecessor bytes, manifest and read-only behavior',async()=>{
 const prev=row(B); // JSON.parse/stringify is byte-identical for the stored compact receipts.
 const a=clone(A);a.predecessor_sha256=prev.body_sha256;a.memory_manifest=buildMemory(a,B).manifest;const head=row(a);
 const DB={prepare(sql){return {bind(){return this},first:async()=>sql.includes('slot<?')?prev:head}}};
 const get=(method='GET')=>worker.fetch(new Request('https://example.test/api/memory/'+a.slot,{method}),{DB});
 let r=await get();assert.equal(r.status,200);assert.equal((await r.json()).binding,'COMMITTED_IN_OBSERVATION_RECEIPT');
 assert.equal((await get('POST')).status,405);
 prev.body+=' ';assert.equal((await get()).status,503);
});
test('declared committed memory without a manifest is not legacy replay',()=>{
 const a=clone(A);a.memory_status='COMMITTED';
 assert.throws(()=>verifyMemory(a,B),/MISSING_COMMITTED_MEMORY_MANIFEST/);
 a.memory_status='HOLD_MEMORY_COMPUTATION_FAILED';
 assert.throws(()=>verifyMemory(a,B),/MEMORY_COMPUTATION_HELD/);
});
test('human-readable report keeps holds and historical scope explicit',async()=>{
 const prev=row(B),a=clone(A);a.predecessor_sha256=prev.body_sha256;a.memory_manifest=buildMemory(a,B).manifest;const head=row(a);
 const DB={prepare(sql){return {bind(){return this},first:async()=>sql.includes('slot<?')?prev:head}}};
 const r=await worker.fetch(new Request('https://example.test/api/memory/'+a.slot+'/report.md'),{DB});
 assert.equal(r.status,200);const body=await r.text();
 assert.match(body,/No production, signing, execution or certification authority/);
 assert.match(body,/HOLD_NO_AUTHORITY/);assert.match(body,/axis\/watchdog-ingest/);assert.match(body,/New revalidation triggers: 0/);
});
test('board stable comparison migration requires review; unchanged signed body with raw drift is quiet',()=>{
 const scope='VERIFIED_BOARD_SIGNED_BODY_V1',stable='2'.repeat(64);
 const p=clone(B);const a=change(o=>{o.sources.board.stable_scope=scope;o.sources.board.stable_sha256=stable});
 assert.equal(buildMemory(a,p).sources.find(x=>x.source==='board').state,'SCOPE_CHANGED');
 assert.equal(buildMemory(a,p).manifest.recheck_count,35);
 p.sources.board.stable_scope=scope;p.sources.board.stable_sha256=stable;p.sources.board.sha256='3'.repeat(64);seal(p);
 const q=buildMemory(a,p);assert.equal(q.sources.find(x=>x.source==='board').state,'UNCHANGED');assert.equal(q.manifest.recheck_count,0);
 a.sources.board.stable_sha256='4'.repeat(64);seal(a);assert.equal(buildMemory(a,p).manifest.recheck_count,35);
});
