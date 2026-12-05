import {readFileSync} from 'node:fs';
import {replay} from './verify.mjs';
import assert from 'node:assert/strict';
const get=n=>readFileSync(new URL('../evidence/'+n,import.meta.url),'utf8');
const raw=get('public-observation.json'),r=JSON.parse(get('report.json')),t=JSON.parse(get('otel.json')),c=JSON.parse(get('ocsf.json'));
console.log(JSON.stringify(replay(r,raw,t,c),null,2));
for(const mutate of [x=>x.outcomes[0].target[x.axes[0]]='REUSED_RESULT',x=>x.event_chain[0].previous_sha256='wrong',x=>x.events.at(-1).value=0,x=>x.dependencies[x.axes[0]]=[]]){
 const x=structuredClone(r);mutate(x);assert.throws(()=>replay(x,raw,t,c));
}
console.log('4 altered report controls rejected');
