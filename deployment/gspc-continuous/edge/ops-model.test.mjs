import {test} from 'node:test';
import assert from 'node:assert/strict';
import {operations,windowStatus,ageState} from './ops-model.mjs';
import {registry} from './specialists.mjs';
const h='a'.repeat(64),p='b'.repeat(64);
const time='2026-12-03T04:15:00Z',now=Date.parse(time);
function fixture(){
 const o={observed_at:time,trigger_kind:'SCHEDULED',state:'REVIEW_REQUIRED',integrity:{board:true,corrections:true,index:true,proof:true},board:{axes:34,index_date:'2026-11-30'},axes:registry.specialists.map((a,i)=>({axis:a.axis,quotation:i===0?'QUOTE_HELD':'NO_LISTED_HOLD',correction:i===0?{id:'C-1'}:null})),adapters:[{source:'a2a',freshness:'CARRIED'}],probes:[{name:'p',state:'MATCH'}],reasons:['INDEX_OUTSIDE_DAILY_WINDOW'],changed_sources:[],new_model_measurements:0};
 return {slot:10,body:JSON.stringify(o),body_sha256:h,predecessor_sha256:p};
}
function history(){return [{slot:10,body_sha256:h,predecessor_sha256:p},{slot:9,body_sha256:p,predecessor_sha256:null}]}
test('canonical 34 specialists and 68 improvements / controls',()=>{assert.equal(registry.specialists.length,34);assert.equal(registry.specialists.flatMap(x=>x.improvements).length,68);assert.equal(registry.specialists.flatMap(x=>x.negative_controls).length,68)});
test('exact roster and read-only queue',()=>{const r=operations(fixture(),history(),now);assert.equal(r.registry.state,'EXACT_ROSTER_MATCH');assert.equal(r.axes.length,34);assert.equal(r.review_queue.length,3);assert.equal(r.production_authority,false);assert.ok(r.review_queue.every(t=>t.authority==='NONE'));assert.ok(r.axes.every(a=>a.work_state==='DECLARED_NOT_EXECUTED'))});
test('roster mismatch and duplicate fail closed',()=>{for(const type of ['missing','duplicate','unverified']){const row=fixture(),o=JSON.parse(row.body);if(type==='missing')o.axes.pop();if(type==='duplicate')o.axes[0]=o.axes[1];if(type==='unverified')o.integrity.board=false;row.body=JSON.stringify(o);const r=operations(row,history(),now);assert.equal(r.registry.state,'HOLD_ROSTER_MISMATCH');assert.ok(r.axes.every(a=>a.specialist===null));assert.ok(r.review_queue.some(t=>t.id==='roster'))}});
test('window detects pointer mismatch',()=>{const x=history();x[0].predecessor_sha256='c'.repeat(64);assert.equal(windowStatus(x,fixture()).state,'POINTER_MISMATCH')});
test('window detects missed slots',()=>{const x=history();x[1].slot=7;assert.equal(windowStatus(x,fixture()).gaps,2)});
test('window detects stale head mismatch',()=>assert.equal(windowStatus(history(),{slot:11,body_sha256:h}).state,'POINTER_MISMATCH'));
test('stale or future heartbeats do not turn into healthy',()=>{assert.equal(ageState(time,now+2101000).state,'STALE_MONITOR_HEARTBEAT');assert.equal(ageState(time,now-61000).state,'INVALID_HEARTBEAT_TIME')});
test('unobserved board has no false roster success',()=>{const row=fixture(),o=JSON.parse(row.body);o.integrity={};o.axes=[];o.board=null;row.body=JSON.stringify(o);const r=operations(row,history(),now);assert.equal(r.board,null);assert.equal(r.registry.state,'HOLD_ROSTER_MISMATCH');assert.equal(r.axes.length,0)});
test('method transitions and signed-body changes create explicit review candidates, wrapper drift does not',()=>{
 const row=fixture(),o=JSON.parse(row.body);o.source_change_events=[{source:'corrections',state:'SIGNED_BODY_UNCHANGED_RAW_CHANGED',raw_changed:true},{source:'index',state:'COMPARISON_BASELINE_CHANGED',raw_changed:true},{source:'board',state:'SIGNED_BODY_CHANGED',raw_changed:true}];row.body=JSON.stringify(o);
 const r=operations(row,history(),now);assert.equal(r.review_queue.filter(t=>t.kind==='source-change').length,2);assert.ok(!r.review_queue.some(t=>t.id==='source:corrections'));assert.equal(r.source_change_events.length,3);
});
