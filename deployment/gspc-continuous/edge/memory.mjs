/** Read-only, three-lane research memory over already verified GSPC receipts.
 * No new source of measurement truth, keys, actor execution or publication authority.
 */
import {createHash} from 'node:crypto';
import {Buffer} from 'node:buffer';
import {verifyReportSet,canonicalReport,reportHash} from './reports.mjs';
const SCHEMA='csoai.gspc-reactive-memory/0.1';
const H=b=>createHash('sha256').update(b).digest();
const sha=b=>H(b).toString('hex');
const HEX=/^[a-f0-9]{64}$/;
const keys=['board','corrections','index','indexSignature','anchors','proof','did'];
const sorted=a=>[...new Set(a)].sort();
const fail=msg=>{throw Error(msg)};
function sourceBinding(o,k){
 const s=o.sources?.[k];
 if(!s||s.state!=='OBSERVED'||!HEX.test(s.sha256??''))return {state:'UNOBSERVABLE',digest:null,scope:null};
 if(k==='corrections'&&o.integrity?.corrections===true&&s.stable_scope==='VERIFIED_CORRECTION_SIGNED_BODY_V1'&&HEX.test(s.stable_sha256??''))return {state:'OBSERVED',digest:s.stable_sha256,scope:s.stable_scope};
 if(k==='board'&&o.integrity?.board===true&&s.stable_scope==='VERIFIED_BOARD_SIGNED_BODY_V1'&&HEX.test(s.stable_sha256??''))return {state:'OBSERVED',digest:s.stable_sha256,scope:s.stable_scope};
 return {state:'OBSERVED',digest:s.sha256,scope:'RAW_BYTES'};
}
function sourceDelta(now,old){
 if(!old)return 'BASELINE';
 if(now.state!=='OBSERVED')return 'UNOBSERVABLE';
 if(old.state!=='OBSERVED')return 'RECOVERED_RECHECK_REQUIRED';
 if(now.scope!==old.scope)return 'SCOPE_CHANGED';
 return now.digest===old.digest?'UNCHANGED':'CHANGED';
}
function view(r,o){
 // Preserve source row projections, not arbitrary JSON stripped of fields.
 // Observation is not an authenticated copy of the entire source row.
 const deps=sorted([...((r.evidence??[]).map(s=>s.source)),...(r.kind==='summary'?keys:[]),'did']);
 let observation,appraisal;
 if(r.kind==='axis'){
  observation={published_status:r.published_status,measurement_kind:r.measurement_kind,separation_state:r.separation_state,measurement:r.measurement};
  appraisal={evidence_state:r.evidence_state,quotation_state:r.quotation_state,correction:r.correction,measurement_age:r.measurement_age,review_state:r.review_state};
 }else if(r.kind==='adapter'){
  observation={adapter:r.adapter,last_good_date:r.last_good_date};
  appraisal={state:r.state,index_date:r.index_date,timestamp_state_publisher_reported:r.timestamp_state_publisher_reported,review_state:r.review_state};
 }else if(r.kind==='index'){
  observation={index_date:r.index_date,index_root:r.index_root,index:r.index};
  appraisal={evidence_state:r.evidence_state,adapters_observed:r.adapters_observed,adapters_fresh:r.adapters_fresh,review_state:r.review_state};
 }else if(r.kind==='summary'){
  observation={axis_expected:r.axis_expected,axis_rows_observed:r.axis_rows_observed,published_measured_axes:r.published_measured_axes,model_comparison_separation:r.model_comparison_separation,new_model_measurements:r.new_model_measurements};
  appraisal={quotation_holds:r.quotation_holds,integrity:r.integrity,interoperability:r.interoperability,reasons:r.reasons,review_state:r.review_state};
 }else fail('UNKNOWN_REPORT_KIND');
 return {id:r.id,kind:r.kind,dependencies:deps,observation_digest:reportHash({id:r.id,observation}),appraisal_digest:reportHash({id:r.id,appraisal}),report_sha256:reportHash(r),observation,appraisal};
}
function snapshot(o){
 const s=verifyReportSet(o);
 if(s.binding!=='COMMITTED_IN_OBSERVATION_RECEIPT')fail('UNBOUND_REPORTS');
 const entries=s.reports.map(r=>view(r,o)).sort((a,b)=>a.id<b.id?-1:a.id>b.id?1:0);
 if(entries.length>100||entries.length<1||new Set(entries.map(r=>r.id)).size!==entries.length)fail('REPORT_ROSTER');
 return {entries,source_bindings:Object.fromEntries(keys.map(k=>[k,sourceBinding(o,k)])),report_root:s.manifest.root_sha256,registry_sha256:s.manifest.registry_sha256};
}
function root(leaves){
 // RFC 9162 tree shape, domain-separated application leaf preimage.
 if(!leaves.length)return sha(Buffer.alloc(0));
 const walk=(a,b)=>{
  if(b-a===1)return H(Buffer.concat([Buffer.from([0]),Buffer.from(leaves[a],'hex')]));
  let k=1;while(k*2<b-a)k*=2;
  return H(Buffer.concat([Buffer.from([1]),walk(a,a+k),walk(a+k,b)]));
 };
 return walk(0,leaves.length).toString('hex');
}
function leaf(lane,r,digest,i){
 return reportHash({profile:SCHEMA,lane,index:i,id:r.id,digest});
}
export function buildMemory(o,prior=null){
 if(!o||!Number.isSafeInteger(o.slot)||o.execution_authority!==false||o.production_release_authority!==false)fail('AUTHORITY_OR_SLOT');
 if(prior&&(!Number.isSafeInteger(prior.slot)||prior.slot>=o.slot||prior.execution_authority!==false||prior.production_release_authority!==false))fail('PRIOR_INVALID');
 const a=snapshot(o),b=prior?snapshot(prior):null;
 if(b&&(!HEX.test(o.predecessor_sha256??'')))fail('PREDECESSOR_MISSING');
 const sources=keys.map(source=>({source,state:sourceDelta(a.source_bindings[source],b?.source_bindings[source]),current:a.source_bindings[source],previous:b?.source_bindings[source]??null,raw_changed:prior?o.sources?.[source]?.sha256!==prior.sources?.[source]?.sha256:null}));
 const changes=new Map(sources.map(s=>[s.source,s.state]));
 const previous=new Map((b?.entries??[]).map(x=>[x.id,x]));
 const roster_changed=!!b&&(a.registry_sha256!==b.registry_sha256||a.entries.length!==b.entries.length||a.entries.some(r=>!previous.has(r.id)));
 const continuity=!prior?'BASELINE_ONLY':o.slot!==prior.slot+1?'GAP_REVIEW_REQUIRED':'ADJACENT_RECEIPTS';
 const globallyBlocked=['board','corrections','index','proof'].some(k=>o.integrity?.[k]!==true)||keys.some(k=>a.source_bindings[k].state!=='OBSERVED');
 const entries=a.entries.map((r,i)=>{
  const p=previous.get(r.id);
  const observed_change=!!p&&r.observation_digest!==p.observation_digest;
  const appraisal_change=!!p&&r.appraisal_digest!==p.appraisal_digest;
  const reasons=[];
  if(!p)reasons.push('BASELINE_REVIEW');
  if(continuity==='GAP_REVIEW_REQUIRED')reasons.push('OBSERVATION_GAP');
  if(roster_changed)reasons.push('ROSTER_CHANGED');
  if(globallyBlocked)reasons.push('REQUIRED_SOURCE_OR_INTEGRITY_HOLD');
  if(observed_change)reasons.push('OBSERVATION_PROJECTION_CHANGED');
  if(appraisal_change)reasons.push('APPRAISAL_CHANGED');
  const affected_sources=r.dependencies.filter(k=>changes.get(k)!=='UNCHANGED'&&changes.get(k)!=='BASELINE');
  if(affected_sources.length)reasons.push('DEPENDENCY_RECHECK');
  if(prior&&o.interoperability!==prior.interoperability)reasons.push('RUNTIME_PROBE_STATE_CHANGED');
  // A quiet cycle is not release eligibility. Every state preserves existing holds.
  const recheck=!!reasons.length;
  const existing_holds=[];
  if(globallyBlocked)existing_holds.push('SOURCE_INTEGRITY_HOLD');
  if(r.kind==='axis'&&r.appraisal.quotation_state!=='NO_LISTED_HOLD')existing_holds.push('QUOTATION_HOLD_OR_UNKNOWN');
  if(r.kind==='adapter'&&(r.appraisal.state!=='FRESH'||r.appraisal.timestamp_state_publisher_reported==='UNCHECKABLE'))existing_holds.push('ADAPTER_REVALIDATION');
  if(r.kind==='index'&&o.reasons?.some(x=>x.startsWith('INDEX_')||x==='ADAPTER_FRESHNESS_OR_PROOF_GAP'))existing_holds.push('INDEX_REVALIDATION');
  if(r.kind==='summary'&&o.state!=='VERIFIED_SNAPSHOT')existing_holds.push('OBSERVATION_REVIEW');
  const admission={state:'HOLD_NO_AUTHORITY',recheck,reasons:sorted(reasons),affected_sources,existing_holds};
  const admission_digest=reportHash({id:r.id,admission});
  return {...r,position:i,prior_observation_digest:p?.observation_digest??null,prior_appraisal_digest:p?.appraisal_digest??null,observed_change,appraisal_change,admission,admission_digest};
 });
 const roots={observation:root(entries.map((r,i)=>leaf('observation',r,r.observation_digest,i))),appraisal:root(entries.map((r,i)=>leaf('appraisal',r,r.appraisal_digest,i))),admission:root(entries.map((r,i)=>leaf('admission',r,r.admission_digest,i)))};
 const manifest={schema:SCHEMA,slot:o.slot,prior_slot:prior?.slot??null,predecessor_sha256:o.predecessor_sha256??null,report_root_sha256:a.report_root,prior_report_root_sha256:b?.report_root??null,registry_sha256:a.registry_sha256,roots,tree_size:entries.length,continuity,source_changes:sources.map(({source,state,raw_changed})=>({source,state,raw_changed})),observation_changes:entries.filter(x=>x.observed_change).length,appraisal_changes:entries.filter(x=>x.appraisal_change).length,recheck_count:entries.filter(x=>x.admission.recheck).length,existing_review_count:entries.filter(x=>x.admission.existing_holds.length).length,production_authority:false,scope:'RECEIPT_DERIVED_PROJECTIONS_NOT_NEW_MEASUREMENTS_OR_WITNESSED_LOG'};
 return {manifest:{...manifest,checkpoint_sha256:reportHash(manifest)},entries,sources};
}
// Receipt readers must check the actual predecessor bytes before calling.
export function verifyMemory(o,prior){
 if(o.memory_status==='COMMITTED'&&!o.memory_manifest)fail('MISSING_COMMITTED_MEMORY_MANIFEST');
 if(o.memory_status==='HOLD_MEMORY_COMPUTATION_FAILED')fail('MEMORY_COMPUTATION_HELD');
 const set=buildMemory(o,prior);
 if(o.memory_manifest&&canonicalReport(o.memory_manifest)!==canonicalReport(set.manifest))fail('MEMORY_MANIFEST_MISMATCH');
 return {...set,binding:o.memory_manifest?'COMMITTED_IN_OBSERVATION_RECEIPT':'REPLAY_NOT_COMMITTED_AT_OBSERVATION'};
}
export function memoryMarkdown(memory,receiptSha,heartbeat){
 const m=memory.manifest,clean=x=>String(x??'UNKNOWN').replace(/[|\r\n<>]/g,' ');
 const out=['# SOVOS reactive evidence memory','',
 '**Research observation only. No production, signing, execution or certification authority.**','',
 '- Slot: '+m.slot+'; predecessor: '+clean(m.prior_slot),
 '- Receipt SHA-256: '+receiptSha,
 '- Memory checkpoint: '+m.checkpoint_sha256,
 '- Binding: '+memory.binding,
 '- Continuity: '+m.continuity,
 '- Monitor heartbeat: '+clean(heartbeat.state),
 '- Report count: '+m.tree_size,
 '- New revalidation triggers: '+m.recheck_count,
 '- Existing report review holds: '+m.existing_review_count,
 '- Observation changes: '+m.observation_changes+'; appraisal changes: '+m.appraisal_changes,'',
 '## Three typed roots','',...Object.entries(m.roots).map(([k,v])=>'- '+k+': '+v),'',
 '## Dependencies and changes','','| Source | State | Raw bytes changed |','|---|---|---|',...m.source_changes.map(x=>'| '+[x.source,x.state,x.raw_changed].map(clean).join(' | ')+' |'),'',
 '## Current review and revalidation','','| Report | Existing holds | New revalidation reasons |','|---|---|---|'];
 for(const r of memory.entries)out.push('| '+[r.id,r.admission.existing_holds.join('; ')||'No listed evidence hold',r.admission.reasons.join('; ')||'No new trigger'].map(clean).join(' | ')+' |');
 out.push('','All entries retain HOLD_NO_AUTHORITY. A quiet cycle never grants release approval. Source-wide revalidation is conservative; the dependency map is limited to report references and DID, not an independently verified complete producer graph. The three roots commit selected report projections, not all underlying source bytes or an externally witnessed transparency log. Historical receipts remain unchanged.','');
 return out.join('\n');
}
