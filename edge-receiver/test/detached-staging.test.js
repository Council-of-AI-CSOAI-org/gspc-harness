import {test} from 'node:test';
import assert from 'node:assert/strict';
import {handleRequest} from '../src/worker.js';
const base='https://staging.invalid/v1/research/detached-selftest';
const fail=()=>{throw Error('NO_UPSTREAM_ALLOWED')};
test('fixed actual historical vectors verify with no authority or upstream fetch',async()=>{
 const r=await handleRequest(new Request(base),fail),x=await r.json();
 assert.equal(r.status,200);assert.equal(x.status,'PASS_HISTORICAL_FIXED_VECTORS');assert.equal(x.verified_samples,2);
 assert.equal(x.largest_body_bytes,54216);assert.equal(x.previous_checkpoint_proofs_rejected,2);assert.equal(x.invalid_proof_resolver_calls,0);
 assert.equal(x.production_authority,false);assert.equal(x.newRootSigning,'HOLD');assert.equal(x.paidAssuranceDelivery,'HOLD');assert.equal(x.live_measurement_freshness,'NOT_ASSESSED');
});
test('no arbitrary query, writes or proxy',async()=>{
 assert.equal((await handleRequest(new Request(base+'?url=https://example.invalid'),fail)).status,400);
 assert.equal((await handleRequest(new Request(base,{method:'POST'}),fail)).status,405);
 assert.equal((await handleRequest(new Request(base+'/other'),fail)).status,404);
});
test('HEAD remains bodyless',async()=>{
 const r=await handleRequest(new Request(base,{method:'HEAD'}),fail);assert.equal(r.status,200);assert.equal(await r.text(),'');
});
test('altered fixture fails closed without a positive result',async()=>{
 const {default:fixture}=await import('../src/detached-fixture.mjs');
 const old=fixture.samples[0].body_b64;
 try{
  fixture.samples[0].body_b64='e30=';
  const r=await handleRequest(new Request(base),fail),x=await r.json();
  assert.equal(r.status,503);assert.equal(x.status,'HOLD_DETACHED_FIXTURE_VERIFICATION');assert.equal(x.production_authority,false);
 }finally{fixture.samples[0].body_b64=old}
});
