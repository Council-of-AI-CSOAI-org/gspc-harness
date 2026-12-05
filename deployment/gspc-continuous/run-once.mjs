import {readdir,readFile,writeFile,link,unlink,stat,statfs,mkdir} from 'node:fs/promises';
import {join} from 'node:path';
import {randomUUID} from 'node:crypto';
import {observe,slotFor,sha,verifyStoredRow,deriveChanges,describeChanges} from './edge/reconcile.mjs';
import {buildReports} from './edge/reports.mjs';
import {buildMemory} from './edge/memory.mjs';
import {attachReview} from './edge/review.mjs';
const dir=process.argv[2];
const trigger=process.argv[3]??'BOOTSTRAP';
if(!dir||!['BOOTSTRAP','SCHEDULED'].includes(trigger))throw Error('Usage: run-once.mjs <private-receipt-directory> [BOOTSTRAP|SCHEDULED]');
await mkdir(dir,{recursive:true,mode:0o700});
const names=(await readdir(dir)).filter(n=>/^\d+\.json$/.test(n)).sort((a,b)=>Number(a.split('.')[0])-Number(b.split('.')[0]));
const fs=await statfs(dir);
const floor=Number(process.env.GSPC_RECEIPT_MIN_FREE_MIB??'2048');
if(!Number.isSafeInteger(floor)||floor<64||floor>2048)throw Error('INVALID_FREE_DISK_FLOOR');
if(fs.bavail*fs.bsize<floor*1024**2)throw Error('INSUFFICIENT_FREE_DISK');
let used=0;for(const n of names)used+=(await stat(join(dir,n))).size;
if(used>256*1024**2)throw Error('RECEIPT_BUDGET_REACHED_ARCHIVE_REVIEW_REQUIRED');
const now=Date.now(),slot=slotFor(now);
const prev=names.length?JSON.parse(await readFile(join(dir,names.at(-1)),'utf8')):null;
if(prev&&!verifyStoredRow(prev))throw Error('PREDECESSOR_RECEIPT_INVALID');
if(prev&&prev.slot>=slot){console.log(JSON.stringify({status:'SKIPPED_DUPLICATE_OR_OLDER',slot}));process.exit(0)}
const observation=await observe(slot,new Date().toISOString());
const prior=prev?JSON.parse(prev.body):null,priorSources=prior?.last_observed_sources??{};
const body={...observation,scheduled_at:new Date(now).toISOString(),trigger_kind:trigger,
 predecessor_sha256:prev?.body_sha256??null,changed_sources:deriveChanges(observation.sources,priorSources),
 source_change_events:describeChanges(observation.sources,priorSources),
 last_observed_sources:{...priorSources,...Object.fromEntries(Object.entries(observation.sources).filter(([,v])=>v.state==='OBSERVED'))},
 missed_slots:prev?Math.max(0,slot-prev.slot-1):null};
body.report_manifest=buildReports(body).manifest;
let memory=null;
try{memory=buildMemory(body,prior);body.memory_manifest=memory.manifest;body.memory_status='COMMITTED'}catch{body.memory_status='HOLD_MEMORY_COMPUTATION_FAILED'}
attachReview(body,prior,memory);
const encoded=JSON.stringify(body);
const row={slot,observed_at:body.observed_at,state:body.state,body:encoded,body_sha256:sha(encoded),predecessor_sha256:body.predecessor_sha256,trigger_kind:trigger};
if(!verifyStoredRow(row))throw Error('GENERATED_RECEIPT_INVALID');
const tmp=join(dir,'.tmp-'+randomUUID());
try{await writeFile(tmp,JSON.stringify(row)+'\n',{flag:'wx',mode:0o600});await link(tmp,join(dir,slot+'.json'))}finally{await unlink(tmp).catch(()=>{})}
console.log(JSON.stringify({status:'RECORDED',slot,state:body.state,integrity:body.integrity,interoperability:body.interoperability,body_sha256:row.body_sha256,report_count:body.report_manifest.report_count,report_root_sha256:body.report_manifest.root_sha256,memory_status:body.memory_status,memory_checkpoint:body.memory_manifest?.checkpoint_sha256??null,review_status:body.review_status,review_open_cases:body.review_ledger?.open_cases??null,review_ledger_sha256:body.review_ledger?.ledger_sha256??null,trigger_kind:trigger}));
