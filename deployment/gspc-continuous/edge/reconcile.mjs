import {createHash} from 'node:crypto';
import {Buffer} from 'node:buffer';
import {checkIntegrity,describeAxis,describeSource,correctionBodyDigest,boardBodyDigest} from './receiver-core.mjs';
import {variants,growth} from './manifest.mjs';
import {axisDetails,indexDetails,buildReports} from './reports.mjs';
import {buildMemory} from './memory.mjs';
import {attachReview} from './review.mjs';
const base='https://councilof.ai';
export const SOURCES={
 board:base+'/api/gspc',corrections:base+'/api/corrections',
 index:base+'/measurement-capsules/v0.2/index.json',
 indexSignature:base+'/measurement-capsules/v0.2/index.signed.json',
 anchors:base+'/measurement-capsules/v0.2/anchors.json',
 proof:base+'/measurement-capsules/v0.2/index.json.ots',
 did:'https://csoai.org/.well-known/did.json'
};
export const sha=b=>createHash('sha256').update(b).digest('hex');
export const VERIFIED_CORRECTION_SCOPE='VERIFIED_CORRECTION_SIGNED_BODY_V1';
export const VERIFIED_BOARD_SCOPE='VERIFIED_BOARD_SIGNED_BODY_V1';
// Stable comparison only after the pinned signature verifier passes; preserve exact raw hashes.
export function stableDigest(source,doc,integrity){
 if(!doc||Array.isArray(doc)||typeof doc!=='object')return null;
 if(source==='board'&&integrity?.board===true&&doc.site_attestation?.signer==='did:web:csoai.org#board-attestation-1'&&doc.site_attestation?.alg==='Ed25519')return boardBodyDigest(doc);
 if(source!=='corrections'||integrity?.corrections!==true)return null;
 const id=doc.signature?.id;
 return typeof id==='string'&&/^[a-f0-9]{64}$/.test(id)&&id===correctionBodyDigest(doc)?id:null;
}
const SLOT=900000;
export const slotFor=t=>Math.floor(t/SLOT);
const safeInt=v=>Number.isSafeInteger(v)&&v>=0;
export async function getBytes(url,fetcher=fetch){
 const c=new AbortController(),timer=setTimeout(()=>c.abort(),12000);
 try{
  const r=await fetcher(url,{redirect:'manual',signal:c.signal,headers:{accept:'*/*','Cache-Control':'no-cache','User-Agent':'CSOAI-GSPC-continuous/0.1'}});
  if(r.status!==200)throw Error('HTTP_'+r.status);
  if(!r.body)throw Error('EMPTY_BODY');
  const reader=r.body.getReader();let count=0;const chunks=[];
  try{for(;;){const {done,value}=await reader.read();if(done)break;count+=value.length;if(count>2000000){await reader.cancel();throw Error('SIZE_LIMIT')}chunks.push(value)}}finally{reader.releaseLock()}
  return Buffer.concat(chunks);
 }finally{clearTimeout(timer)}
}
export function project(input,integrity,at){
 const required=['board','corrections','index','proof'];
 if(required.some(k=>integrity[k]!==true))return {state:'INTEGRITY_FAILED',board:null,axes:[],adapters:[],reasons:['SIGNED_SOURCE_VERIFICATION_FAILED']};
 const axes=input.board.axes;
 const valid=Array.isArray(axes)&&axes.length>0&&axes.every(a=>typeof a.axis==='string'&&a.axis.length>0)&&new Set(axes.map(a=>a.axis)).size===axes.length;
 const t=input.board.totals??{};
 if(!valid||!safeInt(t.axes)||!safeInt(t.measured_axes)||axes.length!==t.axes||axes.filter(a=>a.status==='MEASURED').length!==t.measured_axes)return {state:'REVIEW_REQUIRED',board:null,axes:[],adapters:[],reasons:['ROSTER_OR_MEASURED_COUNT_MISMATCH']};
 const rows=axes.map(a=>({...describeAxis(a.axis,input.board.daily_report_quotation,input.corrections.corrections??[],integrity),measurement_status:a.status??null,kind:a.kind??null,separation:a.separation??null,report_detail:axisDetails(a)}));
 const index_detail=indexDetails(input.index);
 const adapters=Object.keys(input.index.freshness?.adapters??{}).map(k=>describeSource(k,input.index,input.anchors,integrity));
 const reasons=[];
 if(!index_detail.batch_total_reconciles||!index_detail.batch_state_counts_reconcile)reasons.push('INDEX_BATCH_COUNTS_UNCHECKABLE_OR_MISMATCH');
 const today=at.slice(0,10),yesterday=new Date(Date.parse(today)-86400000).toISOString().slice(0,10);
 if(![today,yesterday].includes(input.index.date))reasons.push('INDEX_OUTSIDE_DAILY_WINDOW');
 if(!adapters.length||adapters.some(a=>a.freshness!=='FRESH'||a.timestampState==='UNCHECKABLE'))reasons.push('ADAPTER_FRESHNESS_OR_PROOF_GAP');
 if(rows.some(a=>a.quotation==='HOLD_SCOPE_UNKNOWN'||a.quotation==='QUOTE_HELD'&&a.correction?.reference!=='RESOLVED'))reasons.push('QUOTATION_SCOPE_OR_CORRECTION_UNRESOLVED');
 const comparison=rows.filter(a=>a.kind==='model-comparison');
 const counts={comparison_axes:comparison.length,separated_leads:comparison.filter(a=>a.separation==='SEPARATED').length,ties:comparison.filter(a=>a.separation==='TIE').length,untested_separations:comparison.filter(a=>a.separation==='UNTESTED').length};
 if(Object.entries(counts).some(([k,v])=>t[k]!==v)||counts.separated_leads+counts.ties+counts.untested_separations!==counts.comparison_axes)reasons.push('SEPARATION_TOTALS_MISMATCH');
 return {state:reasons.length?'REVIEW_REQUIRED':'VERIFIED_SNAPSHOT',reasons,board:{axes:t.axes,measured_axes:t.measured_axes,...counts,
   public_count:t.public_count??null,quoted_holds:rows.filter(a=>a.quotation==='QUOTE_HELD').length,
   index_date:input.index.date??null,index_root:input.index.index_root??null,
   source_as_of:input.board.measured_on?.date??null,source_scope:'PUBLISHED_HISTORICAL_MEASUREMENTS_NOT_NEW_MODEL_RUNS'},
   axes:rows,adapters,index_detail};
}
export function compareProbes(results){
 return results.length===3&&results.every(r=>r.state==='MATCH')?'MATCH':'HOLD';
}
export async function observe(slot,at,fetcher=fetch){
 const raw={},sources={};let input=null;let integrity={board:null,corrections:null,index:null,proof:null};
 const entries=Object.entries(SOURCES);
 async function retrieve([key,url]){
  try{const b=await getBytes(url,fetcher);raw[key]=b;sources[key]={url,state:'OBSERVED',sha256:sha(b),bytes:b.length}}
  catch(e){sources[key]={url,state:'UNOBSERVABLE',reason:String(e?.name==='AbortError'?'TIMEOUT':e?.message??'FETCH_ERROR').slice(0,80)}}
 }
 for(let i=0;i<entries.length;i+=4)await Promise.all(entries.slice(i,i+4).map(retrieve));
 let projection={state:'SOURCE_UNOBSERVABLE',reasons:['REQUIRED_SOURCE_MISSING'],board:null,axes:[],adapters:[]};
 if(Object.keys(raw).length===entries.length){
  try{input=Object.fromEntries(Object.entries(raw).map(([k,b])=>[k,k==='proof'?b:JSON.parse(b.toString('utf8'))]));input.indexBytes=raw.index}
  catch{projection.reasons=['SOURCE_PARSE_FAILED']}
  if(input){
   try{integrity=checkIntegrity(input);projection=project(input,integrity,at);
    const stable=stableDigest('corrections',input.corrections,integrity);
    if(stable)Object.assign(sources.corrections,{stable_sha256:stable,stable_scope:VERIFIED_CORRECTION_SCOPE});
    const boardStable=stableDigest('board',input.board,integrity);
    if(boardStable)Object.assign(sources.board,{stable_sha256:boardStable,stable_scope:VERIFIED_BOARD_SCOPE});
   }
   catch{projection={state:'INTEGRITY_FAILED',reasons:['PINNED_VERIFIER_REJECTED'],board:null,axes:[],adapters:[]}}
  }
 }
 const mask=slot%8;
 const expected=variants.find(v=>v.mask===mask),g=growth.find(v=>v.mask===mask);
 const checks=[
  ['cloudflare_js','https://sovos-rooted-evidence-lab-20261203.nicholastempleman.workers.dev/variant/'+mask,expected.sha256],
  ['cloudflare_rust','https://sovos-rust-root-growth-lab.nicholastempleman.workers.dev/growth/'+mask,g.sha256],
  ['huggingface_python','https://nicholastempleman-sovos-rooted-evidence-lab.hf.space/variant/'+mask,expected.sha256]
 ];
 const probes=await Promise.all(checks.map(async([name,url,expected_sha256])=>{
  try{const b=await getBytes(url,fetcher);const observed_sha256=sha(b);return {name,url,expected_sha256,observed_sha256,state:observed_sha256===expected_sha256?'MATCH':'MISMATCH'}}
  catch{return {name,url,expected_sha256,observed_sha256:null,state:'UNOBSERVABLE'}}
 }));
 const interoperability=compareProbes(probes);
 const reasons=[...projection.reasons];if(interoperability!=='MATCH')reasons.push('SYNTHETIC_CROSS_RUNTIME_PROBE_HOLD');
 return {schema:'csoai.gspc-continuous-observation/0.1',slot,observed_at:at,
  state:projection.state==='VERIFIED_SNAPSHOT'&&interoperability!=='MATCH'?'REVIEW_REQUIRED':projection.state,
  reasons,sources,integrity,board:projection.board,axes:projection.axes,adapters:projection.adapters,index_detail:projection.index_detail??null,
  probe_mask:mask,probes,interoperability,execution_authority:false,production_release_authority:false,
  new_model_measurements:0,scope:'READ_ONLY_PUBLIC_SOURCE_RECONCILIATION_AND_SYNTHETIC_INTEROP_PROBES'};
}
export function describeChanges(current,prior){
 return Object.keys(current).sort().map(source=>{
  const x=current[source],y=prior?.[source];
  if(x.state!=='OBSERVED')return {source,state:'UNOBSERVABLE',raw_changed:null};
  if(!y||y.state!=='OBSERVED')return {source,state:'INITIAL_OBSERVATION',raw_changed:null};
  const raw_changed=x.sha256!==y.sha256;
  const xStable=!!x.stable_sha256,yStable=!!y.stable_sha256;
  if(xStable!==yStable||(xStable&&x.stable_scope!==y.stable_scope))
   return {source,state:'COMPARISON_BASELINE_CHANGED',raw_changed};
  if(xStable){
   return {source,state:x.stable_sha256!==y.stable_sha256?'SIGNED_BODY_CHANGED':raw_changed?'SIGNED_BODY_UNCHANGED_RAW_CHANGED':'UNCHANGED',raw_changed};
  }
  return {source,state:raw_changed?'RAW_BYTES_CHANGED':'UNCHANGED',raw_changed};
 });
}
export function deriveChanges(current,prior){
 return describeChanges(current,prior).filter(x=>['SIGNED_BODY_CHANGED','RAW_BYTES_CHANGED'].includes(x.state)).map(x=>x.source);
}
export function verifyStoredRow(row){
 try{
  if(sha(row.body)!==row.body_sha256)return false;
  const x=JSON.parse(row.body);
  return x.slot===row.slot&&x.state===row.state&&x.observed_at===row.observed_at&&
    x.trigger_kind===row.trigger_kind&&x.predecessor_sha256===row.predecessor_sha256&&
    Number.isFinite(Date.parse(x.observed_at))&&Number.isSafeInteger(row.slot)&&
    x.execution_authority===false&&x.production_release_authority===false;
 }catch{return false}
}
export async function reconcile(db,scheduledTime,triggerKind,fetcher=fetch){
 const slot=slotFor(scheduledTime);
 const prev=await db.prepare('SELECT * FROM observations ORDER BY slot DESC LIMIT 1').first();
 if(prev&&prev.slot>=slot)return {status:'SKIPPED_DUPLICATE_OR_OLDER',slot};
 if(prev&&!verifyStoredRow(prev))throw Error('PREDECESSOR_RECEIPT_INVALID');
 const observation=await observe(slot,new Date().toISOString(),fetcher);
 const prior=prev?JSON.parse(prev.body):null;
 const previousDigests=prior?.last_observed_sources??{};
 const last_observed_sources={...previousDigests,...Object.fromEntries(Object.entries(observation.sources).filter(([,v])=>v.state==='OBSERVED'))};
 const body={...observation,scheduled_at:new Date(scheduledTime).toISOString(),trigger_kind:triggerKind,
  predecessor_sha256:prev?.body_sha256??null,changed_sources:deriveChanges(observation.sources,previousDigests),
  source_change_events:describeChanges(observation.sources,previousDigests),last_observed_sources,missed_slots:prev?Math.max(0,slot-prev.slot-1):null};
 body.report_manifest=buildReports(body).manifest;
 let memory=null;
 try{memory=buildMemory(body,prior);body.memory_manifest=memory.manifest;body.memory_status='COMMITTED'}catch{body.memory_status='HOLD_MEMORY_COMPUTATION_FAILED'}
 attachReview(body,prior,memory);
 const encoded=JSON.stringify(body),digest=sha(encoded);
 const result=await db.prepare("INSERT INTO observations(slot,observed_at,state,body,body_sha256,predecessor_sha256,trigger_kind) SELECT ?,?,?,?,?,?,? WHERE NOT EXISTS (SELECT 1 FROM observations WHERE slot>=?) AND COALESCE((SELECT body_sha256 FROM observations ORDER BY slot DESC LIMIT 1),'')=?")
 .bind(slot,body.observed_at,body.state,encoded,digest,body.predecessor_sha256,triggerKind,slot,body.predecessor_sha256??'').run();
 return {status:result.meta.changes===1?'RECORDED':'SKIPPED_CONCURRENT',slot,state:body.state,body_sha256:digest};
}
