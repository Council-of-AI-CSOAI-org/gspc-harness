import {registry} from './specialists.mjs';
const hashOk=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
export function windowStatus(rows,head){
 if(!Array.isArray(rows)||rows.length===0)return {state:'EMPTY',count:0,gaps:null,first_slot:null,last_slot:null,scope:'METADATA_POINTER_CHECK_ONLY'};
 let gaps=0,ok=true;
 for(let i=0;i<rows.length;i++){
  const x=rows[i],next=rows[i+1];
  if(!Number.isSafeInteger(x.slot)||!hashOk(x.body_sha256)||(x.predecessor_sha256!==null&&!hashOk(x.predecessor_sha256)))ok=false;
  if(next){
   if(x.slot<=next.slot||x.predecessor_sha256!==next.body_sha256)ok=false;
   gaps+=Math.max(0,x.slot-next.slot-1);
  }
 }
 if(head&&(rows[0].slot!==head.slot||rows[0].body_sha256!==head.body_sha256))ok=false;
 return {state:ok?'POINTERS_LINKED':'POINTER_MISMATCH',count:rows.length,gaps:ok?gaps:null,first_slot:rows.at(-1).slot,last_slot:rows[0].slot,scope:'METADATA_POINTER_CHECK_ONLY_NOT_INDEPENDENT_WITNESS'};
}
export function ageState(observedAt,now=Date.now()){
 const ms=Date.parse(observedAt),delta=now-ms;
 if(!Number.isFinite(ms)||delta < -60000)return {state:'INVALID_HEARTBEAT_TIME',age_seconds:null};
 const seconds=Math.max(0,Math.floor(delta/1000));
 return {state:seconds>2100?'STALE_MONITOR_HEARTBEAT':'OBSERVATION_AVAILABLE',age_seconds:seconds};
}
export function operations(row,rows,now=Date.now(),catalog=registry){
 const o=JSON.parse(row.body),heartbeat=ageState(o.observed_at,now),history=windowStatus(rows,row);
 const sourceAxes=Array.isArray(o.axes)?o.axes:[];
 const ids=sourceAxes.map(a=>a.axis),specialists=catalog.specialists,lookup=new Map(specialists.map(a=>[a.axis,a]));
 const rosterMatch=o.integrity?.board===true&&sourceAxes.length>0&&ids.length===specialists.length&&new Set(ids).size===ids.length&&new Set(specialists.map(a=>a.axis)).size===specialists.length&&ids.every(id=>lookup.has(id));
 const axes=rosterMatch?sourceAxes.map(a=>({...a,specialist:lookup.get(a.axis),review_state:'HOLD_FOR_QUALIFIED_REVIEW',work_state:'DECLARED_NOT_EXECUTED'})):sourceAxes.map(a=>({...a,specialist:null,review_state:'HOLD_ROSTER_UNVERIFIED',work_state:'UNOBSERVABLE'}));
 const tasks=[];
 const push=(id,priority,kind,title,reason,source,owner)=>tasks.push({id,priority,kind,title,reason,source,owner,authority:'NONE',state:'REVIEW_REQUIRED'});
 if(heartbeat.state!=='OBSERVATION_AVAILABLE')push('heartbeat','P0','infrastructure','Restore observation heartbeat',heartbeat.state,'/api/health','Infrastructure / SRE');
 if(history.state!=='POINTERS_LINKED'||history.gaps>0)push('history','P0','evidence','Reconcile receipt window',history.state+'; gaps '+history.gaps,'/api/history','Evidence science');
 if(o.integrity?.board!==true||o.integrity?.corrections!==true||o.integrity?.index!==true||o.integrity?.proof!==true)push('integrity','P0','evidence','Recover and verify required sources',o.state,'/api/latest','Evidence science');
 if(!rosterMatch)push('roster','P0','axes','Reconcile signed roster with specialist registry','No inferred mappings',catalog.source,'GSPC programme');
 if(o.reasons?.includes('INDEX_OUTSIDE_DAILY_WINDOW'))push('index','P0','freshness','Reconcile daily capsule index','Published index: '+(o.board?.index_date??'UNOBSERVABLE'),'https://councilof.ai/measurement-capsules/v0.2/index.json','Capsule index owner');
 for(const a of o.adapters??[])if(a.freshness!=='FRESH'||a.timestampState==='UNCHECKABLE')push('adapter:'+a.source,'P1','freshness','Revalidate '+a.source,a.freshness+'; last good '+(a.recordedObservationDate??'unknown'),'https://councilof.ai/measurement-capsules/v0.2/index.json','Source adapter owner');
 for(const a of axes)if(a.quotation!=='NO_LISTED_HOLD')push('axis:'+a.axis,'P1','quotation','Review '+a.axis,a.quotation+(a.correction?.id?' · '+a.correction.id:''),'https://councilof.ai/api/corrections',a.specialist?.reviewer_role??'Axis owner');
 for(const e of o.source_change_events??[])if(['COMPARISON_BASELINE_CHANGED','SIGNED_BODY_CHANGED','RAW_BYTES_CHANGED'].includes(e.state))push('source:'+e.source,'P1','source-change','Review source '+e.source,e.state,o.sources?.[e.source]?.url??'/api/latest','Source evidence owner');
 for(const p of o.probes??[])if(p.state!=='MATCH')push('probe:'+p.name,'P1','interop','Recheck '+p.name,p.state,p.url,'Runtime owner');
 return {schema:'csoai.gspc-operations-projection/0.1',scope:'READ_ONLY_REVIEW_QUEUE_NOT_AUTHORIZATION',heartbeat,receipt:{slot:row.slot,sha256:row.body_sha256,predecessor_sha256:row.predecessor_sha256,observed_at:o.observed_at,trigger_kind:o.trigger_kind},history,
  measurement_state:o.state,board:o.board,integrity:o.integrity,adapters:o.adapters,probes:o.probes,reasons:o.reasons,changed_sources:o.changed_sources,source_change_events:o.source_change_events??null,
  registry:{source:catalog.source,revision:catalog.revision,source_sha256:catalog.source_sha256,state:rosterMatch?'EXACT_ROSTER_MATCH':'HOLD_ROSTER_MISMATCH',declared_specialists:specialists.length},
  axes,review_queue:tasks,measurement_scope:'PUBLISHED_MEASUREMENT_OBSERVATION_NOT_NEW_MODEL_INFERENCE',new_model_measurements:o.new_model_measurements,production_authority:false,human_approval:'NOT_OBTAINED'};
}
