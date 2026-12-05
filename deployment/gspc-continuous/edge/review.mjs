/** Durable review candidates; no automatic closure, assignment, signing or execution. */
import {canonicalReport,reportHash} from './reports.mjs';
import {verifyMemory} from './memory.mjs';
const SCHEMA='csoai.reactive-review-ledger/0.1';
const ID=/^(axis|adapter)\/[a-z0-9_-]{1,80}$|^index\/capsules$|^summary$|^system\/memory$/;
const HEX=/^[a-f0-9]{64}$/;
const CODE=/^[A-Z_]{1,100}$/;
const SRC=/^[A-Za-z][A-Za-z0-9_-]{0,79}$/;
const sorted=xs=>[...new Set(xs)].sort();
const require=(v,m)=>{if(!v)throw Error(m)};
const caseId=id=>reportHash({schema:SCHEMA,report_id:id});
const slots=(x,slot)=>Number.isSafeInteger(x)&&x>=0&&x<=slot;
const array=(x,re,n)=>Array.isArray(x)&&x.length<=n&&x.every(v=>typeof v==='string'&&re.test(v))&&canonicalReport(x)===canonicalReport(sorted(x));
function ledgerBody(x){const {ledger_sha256,...body}=x;return body}
export function validateLedger(x,slot){
 require(x&&x.schema===SCHEMA&&x.slot===slot&&x.production_authority===false&&x.human_approval==='NOT_OBTAINED','LEDGER_SCOPE');
 require(x.previous_ledger_sha256===null||HEX.test(x.previous_ledger_sha256),'LEDGER_PREDECESSOR');
 require(Array.isArray(x.cases)&&x.cases.length<=128,'LEDGER_SIZE');
 const ids=new Set();
 for(const c of x.cases){
  require(typeof c.report_id==='string'&&ID.test(c.report_id)&&c.case_id===caseId(c.report_id)&&!ids.has(c.report_id),'CASE_ID');
  ids.add(c.report_id);
  require(c.state==='PENDING_QUALIFIED_REVIEW'&&['ACTIVE','QUIET_PENDING_REVIEW','UNOBSERVABLE_PENDING_REVIEW'].includes(c.signal_state),'CASE_STATE');
  require(slots(c.first_seen_slot,slot)&&slots(c.last_active_slot,slot)&&c.first_seen_slot<=c.last_active_slot&&c.last_observed_slot===slot,'CASE_TIME');
  require(Number.isSafeInteger(c.active_observations)&&c.active_observations>=1&&c.active_observations<=slot-c.first_seen_slot+1,'CASE_COUNT');
  require(array(c.causes,CODE,64)&&c.causes.length>0&&array(c.sources,SRC,32)&&array(c.current_causes,CODE,64),'CASE_CAUSES');
  require(c.current_causes.every(v=>c.causes.includes(v)),'CASE_CAUSE_HISTORY');
 }
 require(canonicalReport(x.cases.map(c=>c.report_id))===canonicalReport([...ids].sort()),'CASE_ORDER');
 require(x.open_cases===x.cases.length&&x.active_cases===x.cases.filter(c=>c.signal_state==='ACTIVE').length&&x.quiet_pending_cases===x.cases.filter(c=>c.signal_state==='QUIET_PENDING_REVIEW').length&&x.unobservable_pending_cases===x.cases.filter(c=>c.signal_state==='UNOBSERVABLE_PENDING_REVIEW').length,'LEDGER_COUNTS');
 require(x.ledger_sha256===reportHash(ledgerBody(x)),'LEDGER_DIGEST');
 return true;
}
export function buildReview(o,prior,memory){
 require(Number.isSafeInteger(o.slot)&&o.execution_authority===false&&o.production_release_authority===false,'REVIEW_SCOPE');
 require(!prior||Number.isSafeInteger(prior.slot)&&prior.slot<o.slot,'REVIEW_PRIOR');
 let prev=null;
 if(prior?.review_ledger){
  require(prior.review_status==='COMMITTED','PRIOR_REVIEW_STATUS');
  validateLedger(prior.review_ledger,prior.slot);prev=prior.review_ledger;
 }else require(!prior?.review_status,'PRIOR_REVIEW_UNVERIFIABLE');
 const past=new Map((prev?.cases??[]).map(c=>[c.report_id,c]));
 const active=new Map(),visible=new Set();
 // Explicit failure is an open system case, never an empty or healthy queue.
 const usable=!!memory&&o.memory_status==='COMMITTED'&&o.memory_manifest&&memory.manifest.checkpoint_sha256===o.memory_manifest.checkpoint_sha256;
 if(usable){
  for(const e of memory.entries){
   require(ID.test(e.id)&&!visible.has(e.id),'REVIEW_REPORT_ID');visible.add(e.id);
   const causes=sorted([...e.admission.reasons,...e.admission.existing_holds]);
   if(causes.length)active.set(e.id,{causes,sources:sorted(e.admission.affected_sources)});
  }
 }else active.set('system/memory',{causes:['MEMORY_COMPUTATION_OR_EVIDENCE_HOLD'],sources:[]});
 const cases=[];
 for(const id of sorted([...past.keys(),...active.keys()])){
  const old=past.get(id),now=active.get(id);
  const present=usable&&(visible.has(id)||id==='system/memory');
  cases.push({case_id:caseId(id),report_id:id,state:'PENDING_QUALIFIED_REVIEW',
   signal_state:now?'ACTIVE':present?'QUIET_PENDING_REVIEW':'UNOBSERVABLE_PENDING_REVIEW',
   first_seen_slot:old?.first_seen_slot??o.slot,last_active_slot:now?o.slot:old.last_active_slot,last_observed_slot:o.slot,
   active_observations:(old?.active_observations??0)+(now?1:0),
   causes:sorted([...(old?.causes??[]),...(now?.causes??[])]),
   sources:sorted([...(old?.sources??[]),...(now?.sources??[])]),current_causes:now?.causes??[]});
 }
 const body={schema:SCHEMA,slot:o.slot,previous_ledger_sha256:prev?.ledger_sha256??null,
  memory_checkpoint_sha256:usable?memory.manifest.checkpoint_sha256:null,
  open_cases:cases.length,active_cases:cases.filter(c=>c.signal_state==='ACTIVE').length,
  quiet_pending_cases:cases.filter(c=>c.signal_state==='QUIET_PENDING_REVIEW').length,
  unobservable_pending_cases:cases.filter(c=>c.signal_state==='UNOBSERVABLE_PENDING_REVIEW').length,
  cases,production_authority:false,human_approval:'NOT_OBTAINED',scope:'PERSISTED_REVIEW_CANDIDATES_NO_CLOSURE_AUTHORITY'};
 const ledger={...body,ledger_sha256:reportHash(body)};validateLedger(ledger,o.slot);
 return ledger;
}
export function attachReview(o,prior,memory){
 try{o.review_ledger=buildReview(o,prior,memory);o.review_status='COMMITTED'}
 catch{o.review_status='HOLD_REVIEW_LEDGER_FAILED'}
 return o;
}
export function verifyReview(o,prior){
 require(o.review_status==='COMMITTED'&&o.review_ledger,'REVIEW_LEDGER_UNCOMMITTED');
 let memory=null;
 if(o.memory_status==='COMMITTED')memory=verifyMemory(o,prior);
 const expected=buildReview(o,prior,memory);
 validateLedger(o.review_ledger,o.slot);
 require(canonicalReport(expected)===canonicalReport(o.review_ledger),'REVIEW_LEDGER_REPLAY_MISMATCH');
 return expected;
}
export function reviewMarkdown(x,receipt,heartbeat){
 const out=['# SOVOS persistent review queue','',
 '**No automatic closure, approval or execution. A quiet signal is not a resolved case.**','',
 '- Slot: '+x.slot,'- Receipt SHA-256: '+receipt,'- Ledger SHA-256: '+x.ledger_sha256,
 '- Heartbeat: '+heartbeat.state,'- Open cases: '+x.open_cases,'- Active: '+x.active_cases,
 '- Quiet but pending: '+x.quiet_pending_cases,'- Unobservable but pending: '+x.unobservable_pending_cases,'',
 '| Report | Signal | First slot | Last active | Current reasons |','|---|---|---|---|---|'];
 for(const c of x.cases)out.push('| '+[c.report_id,c.signal_state,c.first_seen_slot,c.last_active_slot,c.current_causes.join('; ')||'Awaiting qualified review'].join(' | ')+' |');
 out.push('','Case IDs are stable per report. Ledger transitions are bound to persisted observations. Closure requires a separately designed authenticated human decision path; none is implemented here. The first ledger begins at deployment, not at the first historical observation.','');
 return out.join('\n');
}
