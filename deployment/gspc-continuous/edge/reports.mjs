/** Deterministic, read-only observation reports. No model execution or release authority. */
import {createHash} from 'node:crypto';
import {registry} from './specialists.mjs';
export const REPORT_VERSION='csoai.gspc-observation-report/0.1';
const sha=b=>createHash('sha256').update(b).digest('hex');
const integer=v=>Number.isSafeInteger(v)&&v>=0?v:null;
const str=v=>typeof v==='string'&&v.length<=2048?v:null;
const digest=v=>typeof v==='string'&&/^[a-f0-9]{64}$/.test(v)?v:null;
const object=v=>v!==null&&typeof v==='object'&&!Array.isArray(v);
const own=(o,k)=>Object.hasOwn(o,k);
const axesById=new Map(registry.specialists.map(x=>[x.axis,x]));
const EXPECTED_ADAPTERS=['a2a_card','busabase','claim_watch','contract_parity','cross_ledger','meok','mill_cross_runtime','mill_cross_runtime-batch2','operations','public_signals','self_parity','tool_drift'];
export function canonicalReport(v){
 if(Array.isArray(v))return '['+v.map(canonicalReport).join(',')+']';
 if(object(v))return '{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+canonicalReport(v[k])).join(',')+'}';
 return JSON.stringify(v);
}
export const reportHash=v=>sha(canonicalReport(v));
function fieldState(a,k){
 if(!own(a,k))return 'ABSENT_DIRECT_FIELD';
 const v=a[k];
 return v===null||v===''||(Array.isArray(v)&&v.length===0)?'EMPTY_DIRECT_FIELD':'PRESENT_NOT_VALIDATED';
}
// Capture only a bounded allowlist of signed-board metadata, never held scores.
export function axisDetails(a){
 const t=object(a.measurement_time)?a.measurement_time:null;
 return {
  family:str(a.family),published_row_count:integer(a.n),row_count_scope:'PUBLISHER_REPORTED_AXIS_ROWS_NOT_COMMON_SAMPLE',
  measurement_time:t?{state:str(t.state),precision:str(t.precision),observed_on:str(t.observed_on),observed_at:str(t.observed_at),source:str(t.source),source_field:str(t.source_field)}:null,
  peritem_file_sha256:digest(a.peritem_file_sha256),
  required_direct_fields:(axesById.get(a.axis)?.required_fields??[]).map(field=>({field,state:fieldState(a,field)})),
  field_scope:'DIRECT_FIELD_PRESENCE_ONLY_NO_ALIAS_OR_SEMANTIC_VALIDATION'
 };
}
// The signed index authenticates its declared metadata, not every child capsule.
export function indexDetails(x){
 const items=Array.isArray(x.batches)?x.batches:[];
 const batches=items.map((b,i)=>{
  const states=object(b.states)?Object.entries(b.states).map(([state,n])=>({state:str(state),count:integer(n)})):[];
  const n=integer(b.n_capsules);
  return {ordinal:i+1,adapter:str(b.adapter),kind:str(b.kind),capsules:n,states,merkle_root:digest(b.merkle_root),
   record_sha256:digest(b.record_sha256),capsules_sha256:digest(b.capsules_sha256),
   signature_state_publisher_reported:str(b.signature_state),timestamp_state_publisher_reported:str(b.ots_state),
   state_counts_reconcile:n!==null&&states.length>0&&states.every(s=>s.state!==null&&s.count!==null)&&states.reduce((sum,s)=>sum+s.count,0)===n};
 });
 const total=integer(x.n_capsules_total),sum=batches.every(b=>b.capsules!==null)?batches.reduce((s,b)=>s+b.capsules,0):null;
 return {date:str(x.date),as_of:str(x.as_of),root:digest(x.index_root),chain_sequence:integer(x.chain_seq),previous_index_sha256:digest(x.prev_index_sha256),previous_index_root:digest(x.prev_index_root),gap_days:integer(x.gap_days),
  capsule_count_publisher_reported:total,batch_count:batches.length,batch_capsule_sum:sum,
  batch_total_reconciles:Array.isArray(x.batches)&&total!==null&&sum===total,
  batch_state_counts_reconcile:batches.length>0&&batches.every(b=>b.state_counts_reconcile),
  batches,root_rule:str(x.index_root_rule),authority_state:str(x.authority_state),
  child_capsules_recomputed:false,previous_index_retrieved_and_verified:false,timestamp_scope:'DETACHED_FILE_COMMITMENT_ONLY'};
}
function sourceRef(o,k){const s=o.sources?.[k];return {source:k,state:s?.state??'UNOBSERVABLE',url:str(s?.url),sha256:digest(s?.sha256),stable_sha256:digest(s?.stable_sha256),stable_scope:str(s?.stable_scope)}}
function age(t,observed){
 const d=t?.precision==='day'?t.observed_on:t?.precision==='instant'?t.observed_at:null;
 if(!d)return {state:'MEASUREMENT_TIME_UNOBSERVABLE',age_days:null};
 if(t.precision==='day'&&!/^\d{4}-\d{2}-\d{2}$/.test(d))return {state:'MEASUREMENT_TIME_UNOBSERVABLE',age_days:null};
 const m=Date.parse(t.precision==='day'?d+'T00:00:00Z':d),o=Date.parse(observed);
 if(!Number.isFinite(m)||!Number.isFinite(o)||m>o)return {state:'MEASUREMENT_TIME_INVALID_OR_FUTURE',age_days:null};
 if(t.precision==='day'&&new Date(m).toISOString().slice(0,10)!==d)return {state:'MEASUREMENT_TIME_INVALID_OR_FUTURE',age_days:null};
 return {state:t.precision==='day'?'CALENDAR_DAY_AGE':'ELAPSED_WHOLE_DAY_AGE',age_days:t.precision==='day'?Math.floor((Date.parse(observed.slice(0,10)+'T00:00:00Z')-m)/86400000):Math.floor((o-m)/86400000)};
}
export function buildReports(o){
 const rows=Array.isArray(o.axes)?o.axes:[],ids=rows.map(x=>x.axis);
 const matched=o.integrity?.board===true&&ids.length===registry.specialists.length&&new Set(ids).size===ids.length&&ids.every(x=>axesById.has(x));
 const indexVerified=o.integrity?.index===true&&o.integrity?.proof===true;
 const ctx={schema:REPORT_VERSION,slot:o.slot,observed_at:o.observed_at,observation_state:o.state,
  registry_revision:registry.revision,registry_sha256:registry.source_sha256,authority:'NONE_RESEARCH_OBSERVATION_ONLY',human_approval:'NOT_OBTAINED',new_measurement_performed:false};
 const reports=registry.specialists.map(s=>{
  const a=matched?rows.find(x=>x.axis===s.axis):null,detail=a?.report_detail??null;
  return {...ctx,id:'axis/'+s.axis,kind:'axis',axis:s.axis,
   evidence_state:a?'VERIFIED_PUBLISHED_BOARD_ROW_NOT_REMEASURED':'UNOBSERVABLE_OR_ROSTER_HOLD',
   published_status:a?.measurement_status??null,measurement_kind:a?.kind??null,
   separation_state:a?.separation??null,quotation_state:a?.quotation??'HOLD_SCOPE_UNKNOWN',correction:a?.correction??null,
   measurement:detail,measurement_age:age(detail?.measurement_time,o.observed_at),
   evidence:[sourceRef(o,'board'),sourceRef(o,'corrections')],
   specialist:{mission:s.mission,reviewer_role:s.reviewer_role,required_fields:s.required_fields,proposed_improvements:s.improvements,required_negative_controls:s.negative_controls,work_state:'DECLARED_NOT_EXECUTED'},
   review_state:'HOLD_FOR_QUALIFIED_REVIEW',reason:!a?'SIGNED_ROSTER_NOT_VERIFIED':a.quotation==='QUOTE_HELD'?'QUOTATION_HELD':!detail?'LEGACY_RECEIPT_NO_MEASUREMENT_TIME_PROJECTION':'HISTORICAL_OBSERVATION_NOT_NEW_MEASUREMENT'
  };
 });
 const adapterRows=Array.isArray(o.adapters)?o.adapters:[],adapterNames=[...new Set([...EXPECTED_ADAPTERS,...adapterRows.map(a=>a.source).filter(v=>typeof v==='string'&&/^[a-z0-9_-]{1,80}$/.test(v))])].sort();
 for(const name of adapterNames){
  const a=indexVerified?adapterRows.find(x=>x.source===name):null;
  reports.push({...ctx,id:'adapter/'+name,kind:'adapter',adapter:name,
   state:a?.freshness??'UNOBSERVABLE',last_good_date:a?.recordedObservationDate??null,index_date:a?.indexDate??null,
   timestamp_state_publisher_reported:a?.timestampState??null,
   review_state:a?.freshness==='FRESH'?'OBSERVED_FRESH_NO_RELEASE_AUTHORITY':'REVALIDATION_REQUIRED',
   evidence:[sourceRef(o,'index'),sourceRef(o,'indexSignature'),sourceRef(o,'proof')],
   scope:'SIGNED_INDEX_ADAPTER_STATE_NOT_SOURCE_PRODUCER_EXECUTION'});
 }
 const index=indexVerified?o.index_detail??null:null;
 reports.push({...ctx,id:'index/capsules',kind:'index',evidence_state:!indexVerified?'UNOBSERVABLE_OR_INTEGRITY_HOLD':index?'VERIFIED_INDEX_METADATA':'LEGACY_RECEIPT_NO_BATCH_PROJECTION',
  index_date:indexVerified?o.board?.index_date??index?.date??null:null,index_root:indexVerified?o.board?.index_root??index?.root??null:null,
  index,adapter_reports:adapterNames.length,adapters_observed:indexVerified?adapterRows.length:0,adapters_fresh:indexVerified?adapterRows.filter(a=>a.freshness==='FRESH').length:null,
  review_state:'HOLD_NO_RELEASE_AUTHORITY',evidence:[sourceRef(o,'index'),sourceRef(o,'indexSignature'),sourceRef(o,'anchors'),sourceRef(o,'proof')]});
 reports.push({...ctx,id:'summary',kind:'summary',axis_expected:registry.specialists.length,axis_rows_observed:matched?rows.length:0,
  published_measured_axes:matched?o.board?.measured_axes??null:null,quotation_holds:matched?rows.filter(a=>a.quotation==='QUOTE_HELD').length:null,
  model_comparison_separation:matched?{axes:o.board?.comparison_axes??null,separated:o.board?.separated_leads??null,ties:o.board?.ties??null,untested:o.board?.untested_separations??null}:null,
  integrity:o.integrity??{},interoperability:o.interoperability??null,probes:o.probes??[],reasons:o.reasons??[],
  new_model_measurements:o.new_model_measurements??null,source_change_events:o.source_change_events??null,source_refs:Object.keys(o.sources??{}).sort().map(k=>sourceRef(o,k)),
  review_state:'HOLD_NO_RELEASE_AUTHORITY'});
 const entries=reports.map(r=>({id:r.id,sha256:reportHash(r)}));
 return {manifest:{schema:'csoai.gspc-report-manifest/0.1',slot:o.slot,registry_sha256:registry.source_sha256,report_version:REPORT_VERSION,report_count:reports.length,entries,root_sha256:reportHash(entries),authority:'NONE'},reports};
}
export function verifyReportSet(o){
 const set=buildReports(o);
 if(!o.report_manifest)return {...set,binding:'LEGACY_REPLAY_NOT_COMMITTED_AT_OBSERVATION'};
 if(canonicalReport(o.report_manifest)!==canonicalReport(set.manifest))throw Error('REPORT_MANIFEST_MISMATCH');
 return {...set,binding:'COMMITTED_IN_OBSERVATION_RECEIPT'};
}
const md=v=>String(v??'UNOBSERVABLE').replace(/[|\r\n]/g,' ').replace(/</g,'&lt;').replace(/>/g,'&gt;');
export function reportMarkdown(set,receiptHash){
 const s=set.reports.find(r=>r.id==='summary'),idx=set.reports.find(r=>r.id==='index/capsules'),i=idx.index;
 const out=['# GSPC continuous observation report','',
  '**Research observation only — no certification, signing, new model inference or release authority.**','',
  '- Observation: '+md(s.observed_at)+' (slot '+s.slot+')',
  '- Receipt SHA-256: '+receiptHash,
  '- Report root SHA-256: '+set.manifest.root_sha256,
  '- Binding: '+set.binding,
  '- State: '+s.observation_state,
  '- Registry: '+s.registry_revision,
  '- Axis rows verified: '+s.axis_rows_observed+' / '+s.axis_expected,
  '- Historical measured axes: '+md(s.published_measured_axes),
  '- Quotation holds: '+md(s.quotation_holds),
  '- New model measurements by this receiver: '+md(s.new_model_measurements),
  '- Integrity: '+Object.entries(s.integrity).map(([k,v])=>k+'='+md(v)).join(', '),
  '- Cross-runtime synthetic probe state: '+md(s.interoperability),'',
  '## Evidence limitations','',...s.reasons.map(x=>'- '+md(x)),
  '- Historical measurements retain their producer time; a successful observation does not refresh them.',
  '- Field presence does not establish scientific sufficiency. Proposed controls have not been executed by the report generator.',
  '- All reports require separate qualified review and applicable existing publication gates.','',
  '## Capsule index and adapters','',
  '- Index evidence: '+idx.evidence_state,
  '- Index date: '+md(idx.index_date),
  '- Index root: '+md(idx.index_root),
  '- Fresh adapters: '+md(idx.adapters_fresh)+' / '+idx.adapters_observed];
 if(i)out.push('- Publisher-reported capsules: '+md(i.capsule_count_publisher_reported),'- Batches: '+i.batch_count+'; sum '+md(i.batch_capsule_sum),'- Batch count reconciliation: '+i.batch_total_reconciles+'; within-batch state totals: '+i.batch_state_counts_reconcile,'- Child capsules / previous index independently verified by this report: no / no.');
 out.push('','| Adapter | Publisher state | Last good date | Review |','|---|---|---|---|',...set.reports.filter(r=>r.kind==='adapter').map(r=>'| '+[r.adapter,r.state,r.last_good_date,r.review_state].map(md).join(' | ')+' |'),'',
 '## All 34 specialist axes','','| Axis | Published measurement | Producer time | Age (days) | Quotation |','|---|---|---|---|---|');
 const axes=set.reports.filter(r=>r.kind==='axis');
 for(const a of axes)out.push('| '+[a.axis,a.published_status,a.measurement?.measurement_time?.observed_at??a.measurement?.measurement_time?.observed_on,a.measurement_age.age_days,a.quotation_state].map(md).join(' | ')+' |');
 for(const a of axes){
  out.push('','### '+md(a.axis),'',md(a.specialist.mission),'','- Reviewer: '+md(a.specialist.reviewer_role),'- Evidence: '+a.evidence_state,'- Measurement: '+md(a.measurement_kind)+'; publisher-reported rows: '+md(a.measurement?.published_row_count),'- Quotation: '+a.quotation_state+'; correction: '+md(a.correction?.id),'- Work state: '+a.specialist.work_state,'- Direct field presence: '+(a.measurement?.required_direct_fields?.map(f=>md(f.field)+'='+f.state).join('; ')??'NOT_CAPTURED_IN_RECEIPT'),'',
   'Proposed improvements:',...a.specialist.proposed_improvements.map(v=>'- '+md(v)),'','Required negative controls:',...a.specialist.required_negative_controls.map(v=>'- '+md(v)));
 }
 out.push('','## Source receipts','',...s.source_refs.map(r=>'- '+md(r.source)+': '+md(r.url)+' — '+md(r.state)+'; SHA-256 '+md(r.sha256)),'',
  '## Report manifest','',...set.manifest.entries.map(r=>'- '+r.id+' — '+r.sha256));
 return out.join('\n')+'\n';
}
