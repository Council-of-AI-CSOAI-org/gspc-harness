import {test} from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,readFileSync,writeFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {spawnSync} from 'node:child_process';
const base=new URL('../',import.meta.url),local=p=>fileURLToPath(new URL(p,base));
const data='evidence/protective-reactive-bridge-20261204/';
const paths=['evidence/memory-20261204/cloudflare-0530.json','evidence/review-20261204/cloudflare-0545.json','evidence/producer-review-20261204/cloudflare-0600.json','evidence/producer-review-20261204/cloudflare-0615.json','evidence/batch-0630-20261204/cloudflare-0630.json',data+'cloudflare-1995963.json',data+'cloudflare-1995964.json',data+'cloudflare-1995965.json'].map(local);
const run=(out,input=paths)=>spawnSync(process.execPath,[local('memory-bridge/export-verified-memory.mjs'),out,...input],{encoding:'utf8'});
test('bridge input is byte-identical to actual seven-cycle verified receipt export',()=>{
 const t=mkdtempSync(join(tmpdir(),'sovos-bridge-'));try{
  const out=join(t,'input.json'),r=run(out);
  assert.equal(r.status,0,r.stderr);
  assert.deepEqual(readFileSync(out),readFileSync(local(data+'verified-input.json')));
  const x=JSON.parse(readFileSync(out));
  assert.deepEqual(x.cycles.map(c=>c.recheck_count),[1,35,1,35,0,0,0]);
  assert.ok(x.cycles.every(c=>c.entries.length===48&&c.entries.every(e=>e.admission==='HOLD_NO_AUTHORITY')));
  assert.deepEqual(x.cycles.map(c=>c.review_open),[27,48,48,48,48,48,48]);
 }finally{rmSync(t,{recursive:true,force:true})}
});
test('bridge rejects changed predecessor and skipped slot without writing output',()=>{
 const t=mkdtempSync(join(tmpdir(),'sovos-bridge-'));try{
  const tampered=join(t,'predecessor.json');writeFileSync(tampered,readFileSync(paths[0],'utf8')+' ');
  const a=run(join(t,'out.json'),[tampered,...paths.slice(1)]);
  assert.notEqual(a.status,0);assert.match(a.stderr,/AssertionError/);
  const b=run(join(t,'gap.json'),[paths[0],paths[1],...paths.slice(3)]);
  assert.notEqual(b.status,0);assert.match(b.stderr,/AssertionError/);
 }finally{rmSync(t,{recursive:true,force:true})}
});
