import {reconcile,verifyStoredRow} from './reconcile.mjs';
import {HTML,APP} from './ui.mjs';
import {operations,ageState} from './ops-model.mjs';
import {verifyReportSet,canonicalReport,reportHash,reportMarkdown} from './reports.mjs';
import {verifyMemory,memoryMarkdown} from './memory.mjs';
import {verifyReview,reviewMarkdown} from './review.mjs';
import {workPackets} from './work-packets.mjs';
const headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer'};
const json=(body,status=200)=>new Response(JSON.stringify(body,null,2),{status,headers:{...headers,'Content-Type':'application/json; charset=utf-8'}});
export default {
 async scheduled(controller,env,ctx){ctx.waitUntil(reconcile(env.DB,controller.scheduledTime,'SCHEDULED').then(r=>console.log(JSON.stringify(r))))},
 async fetch(req,env){
  const path=new URL(req.url).pathname;
  if(req.method!=='GET')return json({error:'READ_ONLY'},405);
  if(path==='/')return new Response(HTML,{headers:{...headers,'Content-Type':'text/html; charset=utf-8','Content-Security-Policy':"default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'"}});
  if(path==='/app.js')return new Response(APP,{headers:{...headers,'Content-Type':'text/javascript; charset=utf-8'}});
  const receipt=/^\/api\/receipt\/(0|[1-9][0-9]{0,12})$/.exec(path);
  if(receipt){
   const row=await env.DB.prepare('SELECT * FROM observations WHERE slot=?').bind(Number(receipt[1])).first();
   if(!row)return json({error:'NOT_FOUND'},404);
   if(!verifyStoredRow(row))return json({error:'STORED_DIGEST_MISMATCH'},503);
   return new Response(row.body,{headers:{...headers,'Content-Type':'application/json; charset=utf-8','X-Receipt-SHA256':row.body_sha256}});
  }
  const reportPath=/^\/api\/reports\/(latest|0|[1-9][0-9]{0,12})(?:\/(bundle|report\.md|summary|index\/capsules|axis\/[a-z0-9_-]{1,80}|adapter\/[a-z0-9_-]{1,80}))?$/.exec(path);
  if(reportPath){
   const row=reportPath[1]==='latest'?await env.DB.prepare('SELECT * FROM observations ORDER BY slot DESC LIMIT 1').first():await env.DB.prepare('SELECT * FROM observations WHERE slot=?').bind(Number(reportPath[1])).first();
   if(!row)return json({error:'OBSERVATION_NOT_FOUND'},404);
   if(!verifyStoredRow(row))return json({error:'STORED_DIGEST_MISMATCH'},503);
   let set;try{set=verifyReportSet(JSON.parse(row.body))}catch{return json({error:'REPORT_MANIFEST_MISMATCH'},503)}
   const envelope={manifest:set.manifest,binding:set.binding,receipt_sha256:row.body_sha256,receipt_url:'/api/receipt/'+row.slot};
   const view=reportPath[2];
   if(!view)return json(envelope);
   if(view==='bundle')return json({...envelope,reports:set.reports});
   if(view==='report.md')return new Response(reportMarkdown(set,row.body_sha256),{headers:{...headers,'Content-Type':'text/plain; charset=utf-8'}});
   const r=set.reports.find(x=>x.id===view);
   if(!r)return json({error:'REPORT_NOT_FOUND'},404);
   return new Response(canonicalReport(r),{headers:{...headers,'Content-Type':'application/json; charset=utf-8','X-Report-SHA256':reportHash(r),'X-Receipt-SHA256':row.body_sha256,'X-Report-Binding':set.binding}});
  }
  const memoryPath=/^\/api\/memory\/(latest|[1-9][0-9]{0,12})(\/report\.md)?$/.exec(path);
  if(memoryPath){
   const row=memoryPath[1]==='latest'?await env.DB.prepare('SELECT * FROM observations ORDER BY slot DESC LIMIT 1').first():await env.DB.prepare('SELECT * FROM observations WHERE slot=?').bind(Number(memoryPath[1])).first();
   if(!row)return json({error:'OBSERVATION_NOT_FOUND'},404);
   if(!verifyStoredRow(row))return json({error:'STORED_DIGEST_MISMATCH'},503);
   const o=JSON.parse(row.body);
   const prior=await env.DB.prepare('SELECT * FROM observations WHERE slot<? ORDER BY slot DESC LIMIT 1').bind(row.slot).first();
   if(prior&&(!verifyStoredRow(prior)||prior.body_sha256!==row.predecessor_sha256)||!prior&&row.predecessor_sha256!==null)return json({error:'PREDECESSOR_UNVERIFIED'},503);
   try{
    if(o.memory_status==='HOLD_MEMORY_COMPUTATION_FAILED')return json({error:'MEMORY_COMPUTATION_HELD'},503);
    const memory=verifyMemory(o,prior?JSON.parse(prior.body):null),heartbeat=ageState(o.observed_at);
    const status=heartbeat.state==='OBSERVATION_AVAILABLE'||memoryPath[1]!=='latest'?200:503;
    if(memoryPath[2])return new Response(memoryMarkdown(memory,row.body_sha256,heartbeat),{status,headers:{...headers,'Content-Type':'text/plain; charset=utf-8'}});
    return json({...memory,heartbeat,receipt_sha256:row.body_sha256,receipt_url:'/api/receipt/'+row.slot,prior_receipt_url:prior?'/api/receipt/'+prior.slot:null},status);
   }catch{return json({error:'MEMORY_VERIFICATION_FAILED'},503)}
  }
  const reviewPath=/^\/api\/review\/(latest|[1-9][0-9]{0,12})(\/report\.md|\/work)?$/.exec(path);
  if(reviewPath){
   const row=reviewPath[1]==='latest'?await env.DB.prepare('SELECT * FROM observations ORDER BY slot DESC LIMIT 1').first():await env.DB.prepare('SELECT * FROM observations WHERE slot=?').bind(Number(reviewPath[1])).first();
   if(!row)return json({error:'OBSERVATION_NOT_FOUND'},404);
   if(!verifyStoredRow(row))return json({error:'STORED_DIGEST_MISMATCH'},503);
   const o=JSON.parse(row.body);
   if(o.review_status!=='COMMITTED')return json({error:o.review_status??'LEGACY_REVIEW_NOT_COMMITTED'},503);
   const prev=await env.DB.prepare('SELECT * FROM observations WHERE slot<? ORDER BY slot DESC LIMIT 1').bind(row.slot).first();
   if(prev&&(!verifyStoredRow(prev)||prev.body_sha256!==row.predecessor_sha256)||!prev&&row.predecessor_sha256!==null)return json({error:'PREDECESSOR_UNVERIFIED'},503);
   try{
    const ledger=verifyReview(o,prev?JSON.parse(prev.body):null),heartbeat=ageState(o.observed_at),status=heartbeat.state==='OBSERVATION_AVAILABLE'||reviewPath[1]!=='latest'?200:503;
    if(reviewPath[2]==='/work')return json({work:workPackets(o,ledger),heartbeat,receipt_sha256:row.body_sha256},status);
    if(reviewPath[2])return new Response(reviewMarkdown(ledger,row.body_sha256,heartbeat),{status,headers:{...headers,'Content-Type':'text/plain; charset=utf-8'}});
    return json({ledger,heartbeat,receipt_sha256:row.body_sha256,receipt_url:'/api/receipt/'+row.slot},status);
   }catch{return json({error:'REVIEW_LEDGER_VERIFICATION_FAILED'},503)}
  }
  if(path==='/api/operations'){
   const row=await env.DB.prepare('SELECT * FROM observations ORDER BY slot DESC LIMIT 1').first();
   if(!row)return json({service_state:'AWAITING_FIRST_OBSERVATION'},503);
   if(!verifyStoredRow(row))return json({service_state:'STORED_DIGEST_MISMATCH'},503);
   const q=await env.DB.prepare('SELECT slot,observed_at,state,body_sha256,predecessor_sha256,trigger_kind FROM observations WHERE slot<=? ORDER BY slot DESC LIMIT 24').bind(row.slot).all();
   const projection=operations(row,q.results);
   return json({...projection,history_rows:q.results},projection.heartbeat.state==='OBSERVATION_AVAILABLE'?200:503);
  }
  if(path==='/api/history'){
   const q=await env.DB.prepare('SELECT slot,observed_at,state,body_sha256,predecessor_sha256,trigger_kind FROM observations ORDER BY slot DESC LIMIT 24').all();
   return json({scope:'LATEST_24_OBSERVATIONS_NOT_INDEPENDENT_WITNESS',observations:q.results});
  }
  if(path==='/api/latest'||path==='/api/health'){
   const row=await env.DB.prepare('SELECT * FROM observations ORDER BY slot DESC LIMIT 1').first();
   if(!row)return json({service_state:'AWAITING_FIRST_OBSERVATION',observation:null},503);
   if(!verifyStoredRow(row))return json({service_state:'STORED_DIGEST_MISMATCH',observation:null},503);
   const v=JSON.parse(row.body),h=ageState(v.observed_at),age=h.age_seconds,status=h.state;
   const body={service_state:status,age_seconds:age,body_sha256:row.body_sha256,observation:v};
   return json(path==='/api/health'?{service_state:status,age_seconds:age,measurement_state:v.state,trigger_kind:v.trigger_kind,observed_at:v.observed_at,body_sha256:row.body_sha256}:body,status==='OBSERVATION_AVAILABLE'?200:503);
  }
  return json({error:'NOT_FOUND'},404);
 }
};
