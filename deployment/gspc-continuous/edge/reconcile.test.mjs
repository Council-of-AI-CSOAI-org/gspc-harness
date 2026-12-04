import {test} from 'node:test';
import assert from 'node:assert/strict';
import {Buffer} from 'node:buffer';
import {correctionBodyDigest} from './receiver-core.mjs';
import {project,compareProbes,deriveChanges,slotFor,observe,SOURCES,getBytes,sha,reconcile,verifyStoredRow,stableDigest,describeChanges,VERIFIED_CORRECTION_SCOPE} from './reconcile.mjs';
const good={board:true,corrections:true,index:true,proof:true};
const t='2026-12-03T03:40:00Z';
function fixture(){
 return {board:{axes:[{axis:'a',status:'MEASURED',kind:'model-comparison',separation:'TIE'}],totals:{axes:1,measured_axes:1,comparison_axes:1,separated_leads:0,ties:1,untested_separations:0},daily_report_quotation:{held_axes:{},policy_as_of:'2026-12-03'}},corrections:{corrections:[]},index:{date:'2026-12-03',n_capsules_total:1,batches:[{adapter:'one',n_capsules:1,states:{MEASURED:1}}],freshness:{adapters:{one:{state:'FRESH',last_good_date:'2026-12-03'}}}},anchors:{opentimestamps:{state:'PENDING_CALENDAR_COMMITMENT'}}};
}
test('valid snapshot does not grant execution',()=>assert.equal(project(fixture(),good,t).state,'VERIFIED_SNAPSHOT'));
test('failed signature prevents publication projection',()=>{const r=project(fixture(),{...good,index:false},t);assert.equal(r.state,'INTEGRITY_FAILED');assert.equal(r.board,null)});
test('stale index, stale adapter hold',()=>{const x=fixture();x.index.date='2026-11-30';x.index.freshness.adapters.one.state='CARRIED';assert.deepEqual(project(x,good,t).reasons,['INDEX_OUTSIDE_DAILY_WINDOW','ADAPTER_FRESHNESS_OR_PROOF_GAP'])});
test('unknown quotation scope and missing correction hold',()=>{const x=fixture();x.board.daily_report_quotation.held_axes={a:'missing'};assert.ok(project(x,good,t).reasons.includes('QUOTATION_SCOPE_OR_CORRECTION_UNRESOLVED'))});
test('roster mismatch and duplicate axis block projection',()=>{const x=fixture();x.board.axes.push(x.board.axes[0]);x.board.totals.axes=2;x.board.totals.measured_axes=2;assert.equal(project(x,good,t).board,null)});
test('separation totals cannot turn ties into leaders',()=>{const x=fixture();x.board.totals.separated_leads=1;assert.ok(project(x,good,t).reasons.includes('SEPARATION_TOTALS_MISMATCH'))});
test('probe mismatch or missing remains HOLD',()=>{assert.equal(compareProbes([{state:'MATCH'},{state:'MATCH'},{state:'MISMATCH'}]),'HOLD');assert.equal(compareProbes([{state:'MATCH'}]),'HOLD');assert.equal(compareProbes(Array(3).fill({state:'MATCH'})),'MATCH')});
test('source change uses only last observed digest, outage is not a changed source',()=>{assert.deepEqual(deriveChanges({a:{state:'OBSERVED',sha256:'x'},b:{state:'UNOBSERVABLE'},c:{state:'OBSERVED',sha256:'z'}},{a:{state:'OBSERVED',sha256:'y'},b:{state:'OBSERVED',sha256:'z'}}),['a'])});
test('fixed 15 minute slot boundaries',()=>{assert.equal(slotFor(899999),0);assert.equal(slotFor(900000),1)});
test('fetch transport rejects redirects/non-200 and oversized bodies',async()=>{await assert.rejects(getBytes('https://example.invalid',async(_url,init)=>{assert.equal(init.redirect,'manual');return new Response('x',{status:302})}),/HTTP_302/);await assert.rejects(getBytes('https://example.invalid',async()=>new Response(new Uint8Array(2000001))),/SIZE_LIMIT/)});
test('missing upstream source returns no board; no authority or false new model count',async()=>{const r=await observe(1,t,async()=>new Response('unavailable',{status:503}));assert.equal(r.state,'SOURCE_UNOBSERVABLE');assert.equal(r.board,null);assert.equal(r.interoperability,'HOLD');assert.equal(r.execution_authority,false);assert.equal(r.new_model_measurements,0);assert.equal(Object.keys(r.sources).length,Object.keys(SOURCES).length)});
test('duplicate schedule is idempotent without re-fetch',async()=>{let fetched=false;const db={prepare:()=>({first:async()=>({slot:100,body:'{}',body_sha256:'x'})})};const r=await reconcile(db,900000*100,'SCHEDULED',async()=>{fetched=true;throw Error('unexpected')});assert.equal(r.status,'SKIPPED_DUPLICATE_OR_OLDER');assert.equal(fetched,false)});
test('SHA-256 standard vector',()=>assert.equal(sha('abc'),'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad'));

test('stored receipt binds state, slot, predecessor and authority',()=>{
 const x={slot:1,state:'REVIEW_REQUIRED',observed_at:t,trigger_kind:'SCHEDULED',predecessor_sha256:null,execution_authority:false,production_release_authority:false};
 const body=JSON.stringify(x),row={...x,body,body_sha256:sha(body)};
 assert.equal(verifyStoredRow(row),true);
 assert.equal(verifyStoredRow({...row,state:'VERIFIED_SNAPSHOT'}),false);
 assert.equal(verifyStoredRow({...row,body:body+' '}),false);
 assert.equal(verifyStoredRow({...row,predecessor_sha256:'forged'}),false);
});
test('invalid predecessor prevents append and source fetch',async()=>{
 let fetched=false;
 const db={prepare:()=>({first:async()=>({slot:1,body:'{}',body_sha256:'bad'})})};
 await assert.rejects(reconcile(db,1800000,'SCHEDULED',async()=>{fetched=true}),/PREDECESSOR_RECEIPT_INVALID/);
 assert.equal(fetched,false);
});

test('stable digest is restricted to verified correction body and fixed signed-field scope',()=>{
 const doc=(checked,entries,drop=['signature_check'])=>({schema:'s',corrections:entries,signature_check:{checked_at:checked,unsigned_wrapper_fields:drop}});
 const a=doc('2026-12-03T04:24:49.697Z',[{id:1}]),b=doc('2026-12-03T04:24:49.830Z',[{id:1}],['corrections','signature_check']),c=doc('2026-12-03T04:24:49.830Z',[{id:2}],['corrections','signature_check']);
 for(const x of [a,b,c])x.signature={id:correctionBodyDigest(x)};
 const verified={corrections:true};
 assert.equal(stableDigest('corrections',a,verified),stableDigest('corrections',b,verified));
 assert.notEqual(stableDigest('corrections',a,verified),stableDigest('corrections',c,verified));
 assert.equal(stableDigest('board',a,verified),null);
 assert.equal(stableDigest('corrections',a,{corrections:false}),null);
 c.signature.id=a.signature.id;assert.equal(stableDigest('corrections',c,verified),null);
});
test('stable change and method migration are explicit and raw drift preserved',()=>{
 const row=(raw,stable,scope=VERIFIED_CORRECTION_SCOPE)=>({state:'OBSERVED',sha256:raw,...(stable?{stable_sha256:stable,stable_scope:scope}:{})});
 assert.deepEqual(deriveChanges({c:row('r2','s1')},{c:row('r1','s1')}),[]);
 assert.deepEqual(describeChanges({c:row('r2','s1')},{c:row('r1','s1')}),[{source:'c',state:'SIGNED_BODY_UNCHANGED_RAW_CHANGED',raw_changed:true}]);
 assert.deepEqual(deriveChanges({c:row('r2','s2')},{c:row('r1','s1')}),['c']);
 assert.equal(describeChanges({c:row('r2','s1')},{c:row('r1')})[0].state,'COMPARISON_BASELINE_CHANGED');
 assert.equal(describeChanges({c:row('r2','s1')},{c:row('r1','s1','DECLARED_UNSIGNED_WRAPPER_FIELDS_REMOVED')})[0].state,'COMPARISON_BASELINE_CHANGED');
 assert.equal(describeChanges({c:{state:'UNOBSERVABLE'}},{c:row('r1','s1')})[0].state,'UNOBSERVABLE');
});
test('verified board stable body excludes only the attestation wrapper and binds all signed fields',()=>{
 const sig={signer:'did:web:csoai.org#board-attestation-1',alg:'Ed25519',sig:'fixture'};
 const a={axes:[{axis:'x',status:'MEASURED'}],metadata:{day:'2026-12-04'},site_attestation:sig};
 const b={site_attestation:{...sig},metadata:{day:'2026-12-04'},axes:[{status:'MEASURED',axis:'x'}]};
 const c={...b,metadata:{day:'2026-12-05'}};
 assert.equal(stableDigest('board',a,{board:true}),stableDigest('board',b,{board:true}));
 assert.notEqual(stableDigest('board',a,{board:true}),stableDigest('board',c,{board:true}));
 assert.equal(stableDigest('board',a,{board:false}),null);
 assert.equal(stableDigest('board',{...a,site_attestation:{...sig,signer:'other'}},{board:true}),null);
});
