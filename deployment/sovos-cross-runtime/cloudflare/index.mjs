import receiptText from './receipt.json';
const enc = new TextEncoder();
const bytes = s => typeof s === 'string' ? enc.encode(s) : s;
const hex = b => [...b].map(x=>x.toString(16).padStart(2,'0')).join('');
const unhex = s => Uint8Array.from(s.match(/../g),x=>parseInt(x,16));
const join = (...xs) => {const a=new Uint8Array(xs.reduce((n,x)=>n+x.length,0));let i=0;for(const x of xs){a.set(x,i);i+=x.length}return a};
const hash = async b=>new Uint8Array(await crypto.subtle.digest('SHA-256',bytes(b)));
const sha=async b=>hex(await hash(b));
function sort(v){if(Array.isArray(v))return v.map(sort);if(v!==null&&typeof v==='object')return Object.fromEntries(Object.keys(v).sort().map(k=>[k,sort(v[k])]));return v;}
const canonical=v=>JSON.stringify(sort(v));
const pretty=v=>JSON.stringify(sort(v),null,2)+'\n';
const require=(condition,msg)=>{if(!condition)throw new Error(msg)};
const schema='csoai.rooted-evidence-fixture/0.1';
const roles={source:{},method:{},policy:{},runtime:{},measurement:{source:'source',method:'method',policy:'policy',runtime:'runtime'},capsule:{measurement:'measurement'},receiver:{capsule:'capsule',runtime:'runtime'},supersession:{previous:'source',replacement:'source'}};
const id=async n=>sha(join(bytes('csoai:root-node:v1\0'),bytes(canonical(n))));
async function merkle(ids){
  require(ids.length>0&&new Set(ids).size===ids.length,'invalid Merkle set');
  let level=await Promise.all([...ids].sort().map(i=>hash(join(Uint8Array.of(0),unhex(i)))));
  while(level.length>1){
    let next=[];
    for(let i=0;i<level.length;i+=2)next.push(i+1<level.length?hash(join(Uint8Array.of(1),level[i],level[i+1])):level[i]);
    level=await Promise.all(next);
  }
  return hex(level[0]);
}
async function validate(g){
  require(Object.keys(g).length>0&&Object.keys(g).length<=10000,'graph size');
  const supers={};
  await Promise.all(Object.entries(g).map(async ([i,n])=>{
    require(canonical(Object.keys(n).sort())===canonical(['kind','parents','payload_sha256','schema']),'node schema');
    require(n.schema===schema&&Object.hasOwn(roles,n.kind)&&await id(n)===i,'node identity');
    require(/^[a-f0-9]{64}$/.test(n.payload_sha256),'payload hash');
    const expected=roles[n.kind];
    require(canonical(Object.keys(n.parents).sort())===canonical(Object.keys(expected).sort()),'roles');
    for(const [role,p] of Object.entries(n.parents))require(g[p]?.kind===expected[role],'parent type');
    if(n.kind==='supersession'){
      const {previous:a,replacement:b}=n.parents;
      require(a!==b&&(!Object.hasOwn(supers,a)||supers[a]===b),'ambiguous replacement');
      supers[a]=b;
    }
  }));
  for(const start of Object.keys(supers)){const seen=new Set();let cur=start;while(Object.hasOwn(supers,cur)){require(!seen.has(cur),'replacement cycle');seen.add(cur);cur=supers[cur]}}
}
function affected(g,seeds){
  const reverse={};
  for(const [i,n] of Object.entries(g)){
    if(n.kind==='supersession')continue;
    for(const p of Object.values(n.parents))(reverse[p]??=[]).push(i);
  }
  const q=[...seeds],seen=new Set(q);
  while(q.length){for(const child of reverse[q.shift()]??[])if(!seen.has(child)){seen.add(child);q.push(child)}}
  return [...seen].sort();
}
async function checkpoint(g,sequence,previous=null){
  await validate(g);
  const seeds=Object.values(g).filter(n=>n.kind==='supersession').map(n=>n.parents.previous);
  return {schema:'csoai.research-checkpoint/0.1',sequence,previous_sha256:previous,node_count:Object.keys(g).length,
    root:await merkle(Object.keys(g)),held:affected(g,seeds),authority:'RESEARCH_ONLY_NO_RELEASE'};
}
export async function fixture(receipt){
  require(JSON.parse(receipt).status==='PASS_INDEPENDENT_BODY_AND_DID_SIGNATURE','receipt status');
  const graph={};
  async function add(kind,payload,parents={}){
    const n={schema,kind,payload_sha256:await sha(payload),parents};const i=await id(n);graph[i]=n;return i;
  }
  const src=await add('source',receipt),other=await add('source','synthetic unrelated data'),
    method=await add('method','synthetic evaluator v1'),policy=await add('policy','synthetic policy v1'),
    runtime=await add('runtime','synthetic runtime A'),runtime2=await add('runtime','synthetic receiver runtime B');
  async function measure(s,version){
    const m=await add('measurement',version,{source:s,method,policy,runtime});
    const c=await add('capsule','compact fixture',{measurement:m});
    const r=await add('receiver','simulated receiver receipt',{capsule:c,runtime:runtime2});
    return [m,c,r];
  }
  const first=await measure(src,'synthetic result A'),unrelated=await measure(other,'synthetic result B');
  const before={...graph},cp0=await checkpoint(before,0);
  const revised=await add('source','synthetic replacement of archived source reference');
  const replacement=await measure(revised,'synthetic result A remeasurement');
  await add('supersession','synthetic source replacement declaration',{previous:src,replacement:revised});
  const cp1=await checkpoint(graph,1,await sha(canonical(cp0)));
  require(canonical(cp1.held)===canonical([src,...first].sort()),'hold scope');
  require([...unrelated,...replacement].every(i=>!cp1.held.includes(i)),'unrelated hold');
  require(Object.entries(before).every(([i,n])=>canonical(n)===canonical(graph[i])),'history changed');
  return {evidence_class:'ARCHIVED_RECEIPT_DIGEST_PLUS_SYNTHETIC_DAG',source_receipt_sha256:await sha(receipt),
    before,after:graph,initial_checkpoint:cp0,next_checkpoint:cp1,metrics:{initial_nodes:Object.keys(before).length,extended_nodes:Object.keys(graph).length,
      new_nodes:Object.keys(graph).length-Object.keys(before).length,held_nodes:cp1.held.length,
      held_capsules:cp1.held.filter(i=>graph[i].kind==='capsule').length,
      unaffected_original_capsules:Object.entries(before).filter(([i,n])=>n.kind==='capsule'&&!cp1.held.includes(i)).length,
      synthetic_receiver_receipts:Object.values(graph).filter(n=>n.kind==='receiver').length,verified_independent_receivers:0},
      production_issuer:'NOT_USED',human_approval:'NOT_OBTAINED',deployment_authority:false};
}

export async function variation(mask){
  require(Number.isInteger(mask)&&mask>=0&&mask<=7,'mask');
  const graph={};
  async function add(kind,payload,parents={}){
    const n={schema,kind,payload_sha256:await sha(payload),parents};const i=await id(n);graph[i]=n;return i;
  }
  const method=await add('method','variant evaluator'),policy=await add('policy','variant policy'),runtime=await add('runtime','variant runtime');
  async function measure(s,label){
    const m=await add('measurement',label,{source:s,method,policy,runtime});
    const c=await add('capsule',label,{measurement:m});
    const r=await add('receiver',label,{capsule:c,runtime});
    return [s,m,c,r];
  }
  const original=[];
  for(let i=0;i<3;i++)original.push(await measure(await add('source','source-'+i+'-old'),'result-'+i+'-old'));
  const before={...graph},cp0=await checkpoint(before,0);
  const expected=[],unchanged=[];
  for(let i=0;i<3;i++){
    if(mask&(1<<i)){
      expected.push(...original[i]);const n=await add('source','source-'+i+'-new');
      await measure(n,'result-'+i+'-new');
      await add('supersession','replace-'+i,{previous:original[i][0],replacement:n});
    }else unchanged.push(...original[i]);
  }
  const cp1=await checkpoint(graph,1,await sha(canonical(cp0)));
  require(canonical(cp1.held)===canonical(expected.sort())&&unchanged.every(i=>!cp1.held.includes(i)),'scope oracle');
  require(Object.entries(before).every(([i,n])=>canonical(n)===canonical(graph[i])),'history changed');
  return {schema:'csoai.synthetic-root-pattern/0.1',mask,before,after:graph,initial_checkpoint:cp0,next_checkpoint:cp1,
    changed_sources:expected.length/4,held_capsules:expected.length/4,unaffected_capsules:unchanged.length/4,oracle_matches:true,deployment_authority:false};
}
export default {async fetch(request){
  const path=new URL(request.url).pathname;
  const match=/^\/variant\/([0-7])$/.exec(path);
  if(request.method!=='GET'||(!match&&!['/','/evidence','/health'].includes(path)))return new Response('Not found',{status:404});
  try{
    const result=path==='/health'?{status:'research-only'}:match?await variation(Number(match[1])):await fixture(receiptText);
    return new Response(pretty(result),{headers:{'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'}});
  }catch{return new Response('Research verification failed',{status:500})}
}};
