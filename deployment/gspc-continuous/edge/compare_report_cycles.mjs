// Compare selected source-qualified report projections, not differing runtime receipt bytes.
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import {verifyStoredRow,sha} from './reconcile.mjs';
import {verifyReportSet,canonicalReport,reportHash} from './reports.mjs';
const dir=process.argv[2];if(!dir)throw Error('Usage: compare_report_cycles.mjs <receipt directory>');
function load(name,file,raw=false){
 const text=readFileSync(join(dir,file),'utf8');
 let o,digest;
 if(raw){o=JSON.parse(text);digest=sha(text)}
 else {const row=JSON.parse(text);if(!verifyStoredRow(row))throw Error(name+' invalid receipt');o=JSON.parse(row.body);digest=row.body_sha256}
 const set=verifyReportSet(o);if(set.binding!=='COMMITTED_IN_OBSERVATION_RECEIPT')throw Error(name+' manifest not committed');
 return {name,o,digest,set};
}
const runs=[load('cloudflare','cloudflare-receipt.json',true),load('openshift','openshift-scheduled-row.json'),load('oracle_validation','oracle-validation-row.json')];
if(!runs.every(r=>r.o.slot===runs[0].o.slot))throw Error('different slot');
function projection(r){
 // Only the comparable public evidence; local observation/receipt/history and raw wrappers remain distinct.
 if(r.kind==='axis')return {axis:r.axis,evidence_state:r.evidence_state,published_status:r.published_status,measurement_kind:r.measurement_kind,separation_state:r.separation_state,quotation_state:r.quotation_state,correction:r.correction,measurement:r.measurement,measurement_age:r.measurement_age,specialist:r.specialist,review_state:r.review_state};
 if(r.kind==='adapter')return {adapter:r.adapter,state:r.state,last_good_date:r.last_good_date,index_date:r.index_date,timestamp_state_publisher_reported:r.timestamp_state_publisher_reported,review_state:r.review_state};
 if(r.kind==='index')return {index_date:r.index_date,index_root:r.index_root,index:r.index,adapters_observed:r.adapters_observed,adapters_fresh:r.adapters_fresh,evidence_state:r.evidence_state};
 return {axis_expected:r.axis_expected,axis_rows_observed:r.axis_rows_observed,published_measured_axes:r.published_measured_axes,quotation_holds:r.quotation_holds,model_comparison_separation:r.model_comparison_separation,integrity:r.integrity,interoperability:r.interoperability,reasons:r.reasons,new_model_measurements:r.new_model_measurements};
}
const ids=runs[0].set.reports.map(r=>r.id);
const rows=ids.map(id=>{
 const digests=runs.map(r=>{const x=r.set.reports.find(v=>v.id===id);return x?reportHash(projection(x)):null});
 return {id,projection_hashes:Object.fromEntries(runs.map((r,i)=>[r.name,digests[i]])),match:digests.every(d=>d!==null&&d===digests[0])};
});
const sourceKeys=Object.keys(runs[0].o.sources??{}).sort();
const source_comparison=sourceKeys.map(source=>{
 const v=runs.map(r=>r.o.sources[source]);
 const hashes=v.map(x=>source==='corrections'&&x?.stable_scope==='VERIFIED_CORRECTION_SIGNED_BODY_V1'?x.stable_sha256:x?.sha256??null);
 return {source,comparison_scope:source==='corrections'?'VERIFIED_SIGNED_BODY_DIGEST':'RAW_BYTES',match:hashes.every(h=>h!==null&&h===hashes[0]),digests:hashes};
});
const out={schema:'csoai.gspc-report-cross-runtime-readback/0.1',slot:runs[0].o.slot,scope:'SAME_OWNER_OBSERVED_SOURCE_PROJECTION_COMPARISON_NOT_INDEPENDENT_MODEL_REPRODUCTION',
 runtimes:runs.map(r=>({name:r.name,trigger:r.o.trigger_kind,observed_at:r.o.observed_at,receipt_sha256:r.digest,report_root_sha256:r.set.manifest.root_sha256,report_count:r.set.manifest.report_count,state:r.o.state})),
 projection_matches:rows.filter(r=>r.match).length,projection_total:rows.length,source_comparison,rows,authority:'NONE'};
console.log(JSON.stringify(out,null,2));
if(!rows.every(r=>r.match)||!source_comparison.every(r=>r.match))process.exitCode=2;
