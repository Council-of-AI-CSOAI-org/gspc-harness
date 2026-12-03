import {reconcile,verifyStoredRow} from './reconcile.mjs';
import {HTML,APP} from './ui.mjs';
const headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer'};
const json=(body,status=200)=>new Response(JSON.stringify(body,null,2),{status,headers:{...headers,'Content-Type':'application/json; charset=utf-8'}});
export default {
 async scheduled(controller,env,ctx){ctx.waitUntil(reconcile(env.DB,controller.scheduledTime,'SCHEDULED').then(r=>console.log(JSON.stringify(r))))},
 async fetch(req,env){
  const path=new URL(req.url).pathname;
  if(req.method!=='GET')return json({error:'READ_ONLY'},405);
  if(path==='/')return new Response(HTML,{headers:{...headers,'Content-Type':'text/html; charset=utf-8','Content-Security-Policy':"default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'"}});
  if(path==='/app.js')return new Response(APP,{headers:{...headers,'Content-Type':'text/javascript; charset=utf-8'}});
  if(path==='/api/history'){
   const q=await env.DB.prepare('SELECT slot,observed_at,state,body_sha256,predecessor_sha256,trigger_kind FROM observations ORDER BY slot DESC LIMIT 24').all();
   return json({scope:'LATEST_24_OBSERVATIONS_NOT_INDEPENDENT_WITNESS',observations:q.results});
  }
  if(path==='/api/latest'||path==='/api/health'){
   const row=await env.DB.prepare('SELECT * FROM observations ORDER BY slot DESC LIMIT 1').first();
   if(!row)return json({service_state:'AWAITING_FIRST_OBSERVATION',observation:null},503);
   if(!verifyStoredRow(row))return json({service_state:'STORED_DIGEST_MISMATCH',observation:null},503);
   const v=JSON.parse(row.body),age=Math.max(0,Math.floor((Date.now()-Date.parse(v.observed_at))/1000));
   const status=age>2100?'STALE_MONITOR_HEARTBEAT':'OBSERVATION_AVAILABLE';
   const body={service_state:status,age_seconds:age,body_sha256:row.body_sha256,observation:v};
   return json(path==='/api/health'?{service_state:status,age_seconds:age,measurement_state:v.state,trigger_kind:v.trigger_kind,observed_at:v.observed_at,body_sha256:row.body_sha256}:body,status==='STALE_MONITOR_HEARTBEAT'?503:200);
  }
  return json({error:'NOT_FOUND'},404);
 }
};
