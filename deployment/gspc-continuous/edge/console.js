'use strict';
const el=id=>document.getElementById(id);
const node=(tag,text,cls)=>{const e=document.createElement(tag);if(text!=null)e.textContent=String(text);if(cls)e.className=cls;return e};
const add=(p,tag,text,cls)=>{const e=node(tag,text,cls);p.append(e);return e};
const clear=id=>el(id).replaceChildren();
const fmt=v=>v==null?'Unknown':String(v);
const safeLink=(parent,text,url)=>{try{const u=new URL(url,location.origin);if(u.protocol!=='https:'&&u.origin!==location.origin)return add(parent,'span',text);const a=add(parent,'a',text);a.href=u.href;return a}catch{return add(parent,'span',text)}};
const tone=s=>['MATCH','VERIFIED','FRESH','NO_LISTED_HOLD','VERIFIED_SNAPSHOT','EXACT_ROSTER_MATCH'].includes(s)?'ok':/FAILED|MISMATCH|UNOBSERVABLE|INVALID|STALE_MONITOR/.test(s)?'bad':'hold';
const pill=(p,s)=>add(p,'span',fmt(s),'pill '+tone(String(s)));
const pair=(p,name,val)=>{const r=add(p,'div',null,'check');add(r,'span',name);pill(r,val)};
const tab=id=>{for(const b of document.querySelectorAll('[role=tab]'))b.setAttribute('aria-selected',String(b.dataset.tab===id));for(const p of document.querySelectorAll('[role=tabpanel]'))p.hidden=p.id!==id;if(id==='reports')loadReports()};
for(const b of document.querySelectorAll('[data-tab],[data-go]'))b.addEventListener('click',()=>tab(b.dataset.tab||b.dataset.go));
let data=null, hist=[], busy=false;
function metric(title,val,note,hold=false){const m=add(el('metrics'),'div',null,'metric');add(m,'div',title,'small');add(m,'div',fmt(val),'value'+(hold?' hold':''));add(m,'div',note,'sub')}
function reset(){for(const id of ['metrics','decision','top-tasks','checks','changes','adapters','axis-list','queue-list','history-list','timeline'])clear(id);for(const id of ['axis-count','queue-count','roster-note','history-state'])el(id).textContent='';data=null;hist=[];reportRequest++;clear('report-list');clear('report-links');el('report-manifest').textContent='No verified observation.';el('receipt-result').textContent='No receipt selected.'}
function axes(){
 clear('axis-list');if(!data)return;
 const q=el('axis-search').value.toLowerCase().trim(),filter=el('axis-filter').value;
 const rows=data.axes.filter(a=>(!q||[a.axis,a.specialist?.reviewer_role,a.specialist?.mission].some(x=>String(x??'').toLowerCase().includes(q)))&&(filter==='all'||(filter==='held'?a.quotation!=='NO_LISTED_HOLD':a.quotation==='NO_LISTED_HOLD')));
 el('axis-count').textContent=rows.length+' / '+data.axes.length+' shown';
 for(const a of rows){
  const d=add(el('axis-list'),'details',null,'axis'),s=add(d,'summary'),l=add(s,'div');add(l,'strong',a.axis);add(l,'div',a.specialist?.reviewer_role??'Unverified roster','small');pill(s,a.quotation);
  const p=add(d,'div',null,'details');add(p,'p','Published state: '+fmt(a.measurement_status)+' · '+fmt(a.kind)+' · '+fmt(a.separation));add(p,'p','Work state: '+fmt(a.work_state)+' · '+fmt(a.review_state));
  if(a.correction?.id){const row=add(p,'p','Correction reference: '+a.correction.id+' · '+a.correction.reference+' ');safeLink(row,'Ledger','https://councilof.ai/api/corrections')}
  if(a.specialist){add(p,'p',a.specialist.mission);for(const [title,values] of [['Required evidence',a.specialist.required_fields],['Proposed improvements',a.specialist.improvements],['Required negative controls',a.specialist.negative_controls]]){add(p,'h3',title);const ul=add(p,'ul');for(const v of values)add(ul,'li',v)}}
 }
 if(!rows.length)add(el('axis-list'),'p','No axes match these filters.','empty');
}
function queue(){
 clear('queue-list');if(!data)return;const f=el('queue-filter').value,rows=data.review_queue.filter(t=>f==='all'||t.priority===f||t.kind===f);
 el('queue-count').textContent=rows.length+' / '+data.review_queue.length+' candidates';
 for(const t of rows){const tr=add(el('queue-list'),'tr');pill(add(tr,'td'),t.priority);const c=add(tr,'td');add(c,'strong',t.title);add(c,'div',t.reason,'small');add(tr,'td',t.owner);safeLink(add(tr,'td'),'Read source',t.source)}
 if(!rows.length){const c=add(add(el('queue-list'),'tr'),'td','No matching review candidates.','empty');c.colSpan=4}
}
let reportRequest=0;
async function loadReports(){
 const request=++reportRequest,slot=data?.receipt?.slot;
 clear('report-list');clear('report-links');el('report-result').textContent='Select Verify to recompute a report digest.';
 if(slot==null){el('report-manifest').textContent='HOLD — no verified observation available.';return}
 el('report-manifest').textContent='Loading manifest for slot '+slot+'…';
 try{
  const base='/api/reports/'+slot,r=await fetch(base,{cache:'no-store'}),m=await r.json();
  if(request!==reportRequest||data?.receipt?.slot!==slot)return;
  if(!r.ok||m.receipt_sha256!==data.receipt.sha256||m.manifest?.slot!==slot)throw Error('Receipt binding mismatch');
  el('report-manifest').replaceChildren();add(el('report-manifest'),'strong',m.manifest.report_count+' reports · '+m.binding);add(el('report-manifest'),'div','Report root: '+m.manifest.root_sha256,'codebox');
  for(const [label,path] of [['Read full report',base+'/report.md'],['Download JSON bundle',base+'/bundle'],['Manifest',base]]){const a=safeLink(el('report-links'),label,path);a.className='action'}
  for(const item of m.manifest.entries){
   const tr=add(el('report-list'),'tr');safeLink(add(tr,'td'),item.id,base+'/'+item.id);add(add(tr,'td'),'code',item.sha256.slice(0,16)+'…');
   const b=add(add(tr,'td'),'button','Verify','action');b.addEventListener('click',async()=>{
    const out=el('report-result');out.textContent='Verifying '+item.id+'…';
    try{const r=await fetch(base+'/'+item.id,{cache:'no-store'});if(!r.ok)throw Error('HTTP '+r.status);
     const bytes=await r.arrayBuffer(),hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),x=>x.toString(16).padStart(2,'0')).join('');
     if(request!==reportRequest)return;
     out.textContent=hash===item.sha256&&hash===r.headers.get('X-Report-SHA256')&&r.headers.get('X-Receipt-SHA256')===m.receipt_sha256?'MATCH — '+item.id+' exact report bytes verified':'HOLD — report digest mismatch';
    }catch(e){out.textContent='HOLD — '+e.message}
   });
  }
 }catch(e){if(request===reportRequest)el('report-manifest').textContent='HOLD — '+e.message}
}
async function verifyReceipt(row){
 const out=el('receipt-result');out.textContent='Verifying exact bytes for slot '+row.slot+'…';
 try{const r=await fetch('/api/receipt/'+row.slot,{cache:'no-store'});if(!r.ok)throw Error('HTTP '+r.status);const b=await r.arrayBuffer(),hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),x=>x.toString(16).padStart(2,'0')).join('');const match=hash===row.body_sha256&&hash===r.headers.get('X-Receipt-SHA256');out.replaceChildren();add(out,'strong',match?'MATCH — exact receipt bytes verified':'HOLD — digest mismatch');add(out,'div',hash,'codebox');safeLink(out,'Open raw receipt','/api/receipt/'+row.slot)}
 catch(e){out.textContent='HOLD — receipt unavailable: '+e.message}
}
function showHistory(){
 clear('history-list');clear('timeline');if(!data)return;
 const h=data.history;el('history-state').textContent=h.state+' · '+h.count+' stored observations in window · '+fmt(h.gaps)+' missing slots within window · metadata pointer check only.';
 for(const r of [...hist].reverse()){const b=add(el('timeline'),'button',null,'tick '+(r.state==='VERIFIED_SNAPSHOT'?'good':r.state==='REVIEW_REQUIRED'?'':'bad'));b.title=r.observed_at+' '+r.state;b.setAttribute('aria-label',b.title);b.addEventListener('click',()=>verifyReceipt(r))}
 for(const r of hist){const tr=add(el('history-list'),'tr');add(tr,'td',r.observed_at);pill(add(tr,'td'),r.state);add(add(tr,'td'),'code',r.body_sha256.slice(0,16)+'…');const b=add(add(tr,'td'),'button','Verify bytes','action');b.addEventListener('click',()=>verifyReceipt(r))}
}
function show(){
 const d=data,b=d.board,a=d.adapters??[],p=d.probes??[],h=d.heartbeat;
 el('heartbeat').className='status '+(h.state==='OBSERVATION_AVAILABLE'?'ok':'bad');el('heartbeat').textContent=h.state==='OBSERVATION_AVAILABLE'?'Monitor receipt available':h.state;
 el('notice').className='note '+(d.measurement_state==='VERIFIED_SNAPSHOT'?'':'warn');
 el('notice').textContent='Last stored observation: '+d.receipt.observed_at+' · age '+fmt(h.age_seconds)+' s · '+d.measurement_state+' · no publication authority.'+(h.state!=='OBSERVATION_AVAILABLE'?' Historical data only; monitor freshness not established.':'');
 clear('metrics');
 metric('Published measured axes',b?b.measured_axes+'/'+b.axes:null,'Historical measurements, not fresh inference');
 metric('Separated leaders',b?b.separated_leads+'/'+b.comparison_axes:null,b?b.ties+' ties · '+b.untested_separations+' untested':'No board projection');
 metric('Fresh adapters',a.length?a.filter(x=>x.freshness==='FRESH').length+'/'+a.length:null,'Source freshness',a.some(x=>x.freshness!=='FRESH'));
 metric('Interop probes',p.length?p.filter(x=>x.state==='MATCH').length+'/'+p.length:null,'Bounded research probes');
 metric('Review candidates',d.review_queue.length,'No automatic approvals',d.review_queue.length>0);
 clear('decision');pair(el('decision'),'Measurement state',d.measurement_state);pair(el('decision'),'Specialist registry',d.registry.state);pair(el('decision'),'Human approval',d.human_approval);add(el('decision'),'p','Index date: '+fmt(b?.index_date)+' · quotation holds: '+fmt(b?.quoted_holds)+' · new model runs in this cycle: '+fmt(d.new_model_measurements),'small');
 clear('top-tasks');for(const t of d.review_queue.slice(0,4)){const row=add(el('top-tasks'),'div',null,'check');add(row,'span',t.title);pill(row,t.priority)}if(!d.review_queue.length)add(el('top-tasks'),'p','No derived review candidates; release remains unauthorized.','small');
 clear('checks');for(const [k,v] of Object.entries(d.integrity??{}))pair(el('checks'),k,v===true?'VERIFIED':v===false?'FAILED':'UNOBSERVABLE');for(const x of p)pair(el('checks'),x.name,x.state);
 clear('changes');if(!d.source_change_events)add(el('changes'),'p','Comparison classification was not recorded for this historical receipt.','small');else for(const e of d.source_change_events){const r=add(el('changes'),'div',null,'check');add(r,'span',e.source);add(r,'span',e.state,'small')}
 clear('adapters');for(const x of a){const tr=add(el('adapters'),'tr');add(tr,'td',x.source);pill(add(tr,'td'),x.freshness);add(tr,'td',fmt(x.recordedObservationDate))}
 if(!a.length){const c=add(add(el('adapters'),'tr'),'td','No verified adapter observation.','empty');c.colSpan=3}
 el('roster-note').replaceChildren();add(el('roster-note'),'span',d.registry.state+' · '+d.registry.declared_specialists+' declared specialists · proposed work, not deployed agents. ');safeLink(el('roster-note'),'Pinned source registry',d.registry.source);
 axes();queue();showHistory();if(!el("reports").hidden)loadReports();
}
async function refresh(){
 if(busy)return;busy=true;el('refresh').disabled=true;
 try{
  const r=await fetch('/api/operations',{cache:'no-store'}),d=await r.json();
  if(!d.receipt||!Array.isArray(d.axes)||!Array.isArray(d.review_queue))throw Error(d.service_state||'Invalid operations response');
  data=d;hist=Array.isArray(d.history_rows)?d.history_rows:[];show();
 }catch(e){reset();el('heartbeat').className='status bad';el('heartbeat').textContent='Observation unavailable';el('notice').className='note warn';el('notice').textContent='HOLD — '+e.message+'. Current data cannot be verified.'}
 finally{busy=false;el('refresh').disabled=false}
}
el('axis-search').addEventListener('input',axes);el('axis-filter').addEventListener('change',axes);el('queue-filter').addEventListener('change',queue);el('refresh').addEventListener('click',refresh);
refresh();setInterval(refresh,60000);
