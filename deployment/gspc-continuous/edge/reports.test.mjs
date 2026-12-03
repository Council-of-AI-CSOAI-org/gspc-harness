import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {registry} from './specialists.mjs';
import {axisDetails,indexDetails,buildReports,verifyReportSet,canonicalReport,reportHash,reportMarkdown} from './reports.mjs';
import {verifyStoredRow} from './reconcile.mjs';
import worker from './index.mjs';
const stamp='2026-12-03T04:30:00Z',h='a'.repeat(64);
const adapterNames=['a2a_card','busabase','claim_watch','contract_parity','cross_ledger','meok','mill_cross_runtime','mill_cross_runtime-batch2','operations','public_signals','self_parity','tool_drift'];
function observation(){
 const o={schema:'csoai.gspc-continuous-observation/0.1',slot:1995858,observed_at:stamp,scheduled_at:stamp,state:'REVIEW_REQUIRED',trigger_kind:'SCHEDULED',predecessor_sha256:null,integrity:{board:true,corrections:true,index:true,proof:true},
 board:{axes:34,measured_axes:34,comparison_axes:14,separated_leads:0,ties:7,untested_separations:7,index_date:'2026-11-30',index_root:h},
 axes:registry.specialists.map((s,i)=>({axis:s.axis,measurement_status:'MEASURED',kind:'model-comparison',separation:'TIE',quotation:i===0?'QUOTE_HELD':'NO_LISTED_HOLD',correction:i===0?{id:'C-1',reference:'RESOLVED'}:null,report_detail:axisDetails({axis:s.axis,n:24,measurement_time:{state:'DAY',precision:'day',observed_on:'2026-08-12'},accuracy:1})})),
 adapters:adapterNames.map(source=>({source,freshness:'CARRIED',recordedObservationDate:'2026-10-25',indexDate:'2026-11-30'})),
 index_detail:indexDetails({date:'2026-11-30',index_root:h,n_capsules_total:3,batches:[{adapter:'a',n_capsules:3,states:{MEASURED:2,UNCHECKABLE:1}}]}),
 reasons:['INDEX_OUTSIDE_DAILY_WINDOW'],sources:{board:{url:'https://councilof.ai/api/gspc',state:'OBSERVED',sha256:h}},probes:[],interoperability:'MATCH',new_model_measurements:0,execution_authority:false,production_release_authority:false};
 return o;
}
test('48 unique reports including every canonical axis and expected adapter',()=>{
 const set=buildReports(observation());assert.equal(set.manifest.report_count,48);assert.equal(new Set(set.reports.map(r=>r.id)).size,48);assert.equal(set.reports.filter(r=>r.kind==='axis').length,34);assert.equal(set.reports.filter(r=>r.kind==='adapter').length,12);
});
test('report manifest binds all exact canonical report hashes and survives serialization',()=>{
 const o=observation();o.report_manifest=buildReports(o).manifest;const replay=verifyReportSet(JSON.parse(JSON.stringify(o)));
 assert.equal(replay.binding,'COMMITTED_IN_OBSERVATION_RECEIPT');for(const [i,r] of replay.reports.entries())assert.equal(reportHash(r),replay.manifest.entries[i].sha256);
 assert.equal(reportHash(replay.manifest.entries),replay.manifest.root_sha256);
});
test('tampering a field or manifest root is rejected',()=>{for(const field of ['measurement','manifest']){const o=observation();o.report_manifest=buildReports(o).manifest;if(field==='measurement')o.axes[0].report_detail.published_row_count++;else o.report_manifest.root_sha256=h;assert.throws(()=>verifyReportSet(o),/REPORT_MANIFEST_MISMATCH/)}});
test('outage retains 34 expected reports but zero observed axes and no scores',()=>{const o=observation();o.axes=[];o.board=null;o.adapters=[];o.integrity={board:null,corrections:null,index:null,proof:null};const r=buildReports(o);assert.equal(r.manifest.report_count,48);assert.ok(r.reports.filter(x=>x.kind==='axis').every(x=>x.published_status===null&&x.quotation_state==='HOLD_SCOPE_UNKNOWN'));assert.equal(r.reports.at(-1).axis_rows_observed,0);assert.equal(r.reports.at(-1).published_measured_axes,null)});
test('duplicate axis rejects entire roster projection',()=>{const o=observation();o.axes[0]=o.axes[1];assert.equal(buildReports(o).reports.at(-1).axis_rows_observed,0)});
test('legacy receipt remains explicitly uncommitted and no missing time invented',()=>{const o=observation();delete o.axes[0].report_detail;delete o.index_detail;const set=verifyReportSet(o);assert.equal(set.binding,'LEGACY_REPLAY_NOT_COMMITTED_AT_OBSERVATION');assert.equal(set.reports[0].measurement_age.age_days,null);assert.equal(set.reports.find(x=>x.kind==='index').index,null)});
test('producer day precision remains a date and no held accuracy is copied',()=>{const a=buildReports(observation()).reports[0];assert.equal(a.quotation_state,'QUOTE_HELD');assert.equal(a.measurement.measurement_time.observed_at,null);assert.equal(a.measurement.measurement_time.observed_on,'2026-08-12');assert.equal(a.measurement_age.age_days,113);assert.equal(Object.hasOwn(a.measurement,'accuracy'),false);assert.equal(a.new_measurement_performed,false)});
test('invalid calendar day and future time not usable',()=>{const o=observation();for(const day of ['2026-02-30','2027-01-01']){o.axes[0].report_detail.measurement_time.observed_on=day;assert.equal(buildReports(o).reports[0].measurement_age.age_days,null)}});
test('batch totals and per-batch state counts require integer counts',()=>{
 for(const n of [2,-1,1.5]){const x=indexDetails({n_capsules_total:3,batches:[{n_capsules:n,states:{MEASURED:3}}]});assert.equal(x.batch_total_reconciles,false);assert.equal(x.batch_state_counts_reconcile,false)}
 const x=indexDetails({n_capsules_total:3,batches:[{n_capsules:3,states:{MEASURED:2}}]});assert.equal(x.batch_total_reconciles,true);assert.equal(x.batch_state_counts_reconcile,false);assert.equal(x.child_capsules_recomputed,false);
});
test('Markdown report includes all axis names and explicit limitations',()=>{const s=verifyReportSet(observation()),m=reportMarkdown(s,h);assert.match(m,/no certification/);assert.match(m,/LEGACY_REPLAY/);for(const a of registry.specialists)assert.ok(m.includes('### '+a.axis+'\n'))});
test('API manifests and exact individual report exports are receipt-bound, no writes',async()=>{
 const o=observation();o.report_manifest=buildReports(o).manifest;
 const body=JSON.stringify(o),row={slot:o.slot,body,body_sha256:createHash('sha256').update(body).digest('hex'),predecessor_sha256:null,observed_at:o.observed_at,state:o.state,trigger_kind:o.trigger_kind};
 assert.ok(verifyStoredRow(row));
 const DB={prepare(){return {bind(){return this},first:async()=>row}}};
 const get=(path,method='GET')=>worker.fetch(new Request('https://test.invalid'+path,{method}),{DB});
 const m=await (await get('/api/reports/latest')).json();assert.equal(m.manifest.report_count,48);
 for(const entry of m.manifest.entries){const r=await get('/api/reports/'+o.slot+'/'+entry.id);assert.equal(r.status,200);assert.equal(createHash('sha256').update(await r.text()).digest('hex'),entry.sha256);assert.equal(r.headers.get('X-Receipt-SHA256'),row.body_sha256)}
 assert.equal((await get('/api/reports/'+o.slot+'/axis/unknown')).status,404);
 assert.equal((await get('/api/reports/latest','POST')).status,405);
 o.report_manifest.root_sha256=h;row.body=JSON.stringify(o);row.body_sha256=createHash('sha256').update(row.body).digest('hex');assert.equal((await get('/api/reports/latest')).status,503)
});
