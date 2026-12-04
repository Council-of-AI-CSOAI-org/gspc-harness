import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import worker from './index.mjs';
import {registry} from './specialists.mjs';
const h=b=>createHash('sha256').update(b).digest('hex');
function fixture(when=new Date().toISOString()){
 const slot=1995857,observation={schema:'csoai.gspc-continuous-observation/0.1',slot,observed_at:when,scheduled_at:when,trigger_kind:'SCHEDULED',state:'REVIEW_REQUIRED',predecessor_sha256:null,integrity:{board:true,corrections:true,index:true,proof:true},axes:registry.specialists.map(x=>({axis:x.axis,quotation:'NO_LISTED_HOLD',measurement_status:'MEASURED',kind:'model-comparison'})),board:{axes:34,measured_axes:34,comparison_axes:14,separated_leads:0,ties:7,untested_separations:7,index_date:'2026-11-30',quoted_holds:0},adapters:[{source:'a',freshness:'CARRIED'}],probes:[],reasons:['INDEX_OUTSIDE_DAILY_WINDOW'],changed_sources:[],new_model_measurements:0,production_release_authority:false,execution_authority:false};
 const body=JSON.stringify(observation);
 return {slot,body,body_sha256:h(body),predecessor_sha256:null,state:observation.state,observed_at:when,trigger_kind:'SCHEDULED'};
}
const db=row=>({prepare(sql){let n;return {bind(x){n=x;return this},async first(){if(sql.includes('WHERE slot=?')&&n!==row?.slot)return null;return row},async all(){return {results:row?[{slot:row.slot,body_sha256:row.body_sha256,predecessor_sha256:row.predecessor_sha256,state:row.state,observed_at:row.observed_at,trigger_kind:row.trigger_kind}]:[]}}}}});
const get=(path,row=fixture(),method='GET')=>worker.fetch(new Request('https://example.test'+path,{method}),{DB:db(row)});
test('console serves accessible sections and self-only script policy',async()=>{const r=await get('/');assert.equal(r.status,200);assert.match(r.headers.get('Content-Security-Policy'),/script-src 'self'/);const b=await r.text();assert.match(b,/GSPC Continuous/);assert.match(b,/Review queue/);assert.match(b,/id="axis-list"/);assert.match(b,/id="receipt-result"/)});
test('operations projection from verified current stored row',async()=>{const r=await get('/api/operations');assert.equal(r.status,200);const b=await r.json();assert.equal(b.registry.state,'EXACT_ROSTER_MATCH');assert.equal(b.axes.length,34);assert.equal(b.history.state,'POINTERS_LINKED');assert.equal(b.production_authority,false)});
test('exact receipt export preserves original body bytes',async()=>{const row=fixture(),r=await get('/api/receipt/'+row.slot,row);assert.equal(r.status,200);assert.equal(r.headers.get('X-Receipt-SHA256'),row.body_sha256);assert.equal(await r.text(),row.body)});
test('tampered receipt cannot project or export',async()=>{const row=fixture();row.body+=' ';for(const path of ['/api/operations','/api/receipt/'+row.slot])assert.equal((await get(path,row)).status,503)});
test('no arbitrary write or malformed slot',async()=>{assert.equal((await get('/api/operations',fixture(),'POST')).status,405);assert.equal((await get('/api/receipt/001')).status,404);assert.equal((await get('/api/receipt/12345678901234')).status,404);assert.equal((await get('/api/receipt/0')).status,404)});
test('stale observations explicitly return 503 historical state',async()=>{const row=fixture(new Date(Date.now()-3600000).toISOString());const r=await get('/api/operations',row);assert.equal(r.status,503);assert.equal((await r.json()).heartbeat.state,'STALE_MONITOR_HEARTBEAT')});
test('no observation fails closed',async()=>{assert.equal((await get('/api/operations',null)).status,503)});
test('generated UI matches checked-in source',async()=>{const {HTML,APP}=await import('./ui.mjs');assert.equal(HTML,readFileSync(new URL('./console.html',import.meta.url),'utf8'));assert.equal(APP,readFileSync(new URL('./console.js',import.meta.url),'utf8'))});
