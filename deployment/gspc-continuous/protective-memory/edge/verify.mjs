import {createHash} from 'node:crypto';
export const sha=b=>createHash('sha256').update(b).digest('hex');
const canonical=v=>Array.isArray(v)?'['+v.map(canonical).join(',')+']':v!==null&&typeof v==='object'?'{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+canonical(v[k])).join(',')+'}':JSON.stringify(v);
function require(x,msg){if(!x)throw Error(msg)}
export function replay(report,rawObservation,otel,ocsf){
 const source=JSON.parse(rawObservation);
 require(sha(rawObservation)===report.source_observation_sha256,'source hash');
 require(Object.keys(source.integrity).length===4&&['board','corrections','index','proof'].every(k=>source.integrity[k]===true),'recorded integrity');
 const axes=source.axes.map(a=>a.axis).sort();
 require(axes.length===34&&new Set(axes).size===34&&canonical(axes)===canonical(report.axes),'axis roster');
 const deps=Object.fromEntries(axes.map((a,i)=>[a,['axis:'+a,'group:'+(i%4),'crypto-policy']]));
 require(canonical(deps)===canonical(report.dependencies),'dependency map');
 const expectedScenarios=axes.map(a=>({name:'single-'+a,kind:'targeted',affected:['axis:'+a]})).concat([
 {name:'group-change',kind:'targeted',affected:['group:0']},
 {name:'crypto-policy-rotation',kind:'targeted',affected:['crypto-policy']},
 {name:'lost-notification',kind:'resolver-only',affected:['group:1']},
 {name:'incomplete-impact',kind:'truncated',affected:['axis:'+axes[0]]},
 {name:'other-tenant-isolation',kind:'other-tenant',affected:['crypto-policy']},
 {name:'revoked-authority',kind:'deny',affected:[]},
 {name:'source-unavailable',kind:'not-current',affected:['group:2']},
 {name:'no-change',kind:'targeted',affected:[]},
 {name:'partial-closure',kind:'closure',affected:[]}]);
 require(report.outcomes.length===43,'scenario count');
 const count=rows=>{const c={};for(const v of Object.values(rows))c[v]=(c[v]??0)+1;return c};
 let checks=0,prior=null;
 for(let i=0;i<report.outcomes.length;i++){
  const r=report.outcomes[i],s=expectedScenarios[i];
  require(canonical({name:r.name,kind:r.kind,affected:r.affected})===canonical(s),'scenario substitution');
  const k=s.kind;const target={},other={};let affectedCount=0;
  for(const a of axes){
   const hit=deps[a].some(x=>s.affected.includes(x));if(hit)affectedCount++;
   target[a]=k==='deny'?'ACCESS_DENIED':k==='closure'?'DEPENDENCY_COVERAGE_INCOMPLETE':k==='not-current'&&hit?'SOURCE_NOT_CURRENT':k==='truncated'||(k==='targeted'||k==='resolver-only')&&hit?'FRESH_RESULT':'REUSED_RESULT';
   other[a]=k==='not-current'&&hit?'SOURCE_NOT_CURRENT':(k==='resolver-only'||k==='other-tenant')&&hit?'FRESH_RESULT':'REUSED_RESULT';
   checks+=2;
  }
  require(canonical(target)===canonical(r.target)&&canonical(other)===canonical(r.other),'disposition');
  require(canonical(count(target))===canonical(r.target_counts)&&canonical(count(other))===canonical(r.other_counts),'count');
  require(r.invalidated===(k==='truncated'?34:k==='targeted'||k==='other-tenant'?affectedCount:0),'invalidation count');
  require(report.events[i].observed.result_sha256===sha(canonical(r)),'event binds scenario');
 }
 require(report.events.length===44&&report.event_chain.length===44,'event count');
 const logs=otel.resourceLogs[0].scopeLogs[0].logRecords;
 require(logs.length===44&&ocsf.length===44,'carrier count');
 for(let i=0;i<44;i++){
  const e=report.events[i];const raw=Object.fromEntries(Object.entries(e).filter(([k])=>!['event_id','signature','anchors'].includes(k)));
  require(e.event_id==='sha256:'+sha(canonical(raw)),'event digest');
  const r=report.event_chain[i],record={sequence:i,event_id:e.event_id,previous_sha256:prior};
  require(r.sequence===i&&r.event_id===e.event_id&&r.previous_sha256===prior&&r.record_sha256===sha(canonical(record)),'chain');
  prior=r.record_sha256;
  require(ocsf[i].finding_info.uid===e.event_id&&logs[i].attributes.some(a=>a.key==='csoai.event_id'&&a.value.stringValue===e.event_id),'carrier identity');
  if(e.state==='UNMEASURED'||e.state==='UNCHECKABLE'){
   require(e.value===null&&!Object.hasOwn(ocsf[i].unmapped.csoai,'value')&&!logs[i].attributes.some(a=>a.key==='gen_ai.evaluation.score.value'),'fabricated score');
  }
 }
 require(prior===report.event_head_sha256&&checks===2924,'report head');
 return {schema:'csoai.protective-memory-edge-replay/0.1',axis_count:34,scenarios:43,disposition_matches:checks,event_hashes_verified:44,carrier_identity_matches:88,event_head_sha256:prior,source_observation_sha256:report.source_observation_sha256,scope:'REPLAY_OF_RECORDED_LAB_OUTPUTS_NOT_LIVE_VENDOR_TELEMETRY_OR_CACHE_EXECUTION',production_authority:false};
}
