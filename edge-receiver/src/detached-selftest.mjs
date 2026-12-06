/** Fixed historical research-vector check only. Never confers live readiness. */
import fixture from './detached-fixture.mjs';
import {authenticate,transition,receive,readBounded,appraisal,PRIOR,HEAD} from './detached-receiver.mjs';
const b64=s=>Uint8Array.from(atob(s),x=>x.charCodeAt(0));
const hex=s=>Uint8Array.from(s.match(/../g),x=>parseInt(x,16));
export async function detachedSelftest(){
 const prior=await authenticate(b64(fixture['prior-index.json']),b64(fixture['prior-index.signed.json']));
 const current=await authenticate(b64(fixture['index.json']),b64(fixture['index.signed.json']));
 transition(prior,current);
 let verified=0,stale=0,resolverCalls=0,invalidResolverCalls=0;
 for(const x of fixture.samples){
  const envelope=hex(x.envelope_hex),body=b64(x.body_b64);
  const result=await receive(envelope,current,x.id,async(d,n)=>{
   resolverCalls++;
   if(d!==x.digest||n!==x.length)throw Error('FIXTURE_BINDING');
   return readBounded(new Response(body,{headers:{'content-length':String(n)}}),n);
  });
  if(result.body_state!=='ORIGINAL_BODY_VERIFIED')throw Error('BODY_UNVERIFIED');
  verified++;
  const old=envelope.slice();old.set(hex(PRIOR),4);
  const blocked=await receive(old,current,x.id,()=>{invalidResolverCalls++;return body});
  if(blocked.state!=='REJECTED')throw Error('PREVIOUS_CHECKPOINT_ACCEPTED');
  stale++;
 }
 let rollback=false;try{transition(current,prior)}catch{rollback=true}
 if(!rollback||invalidResolverCalls||verified!==2||resolverCalls!==2)throw Error('POLICY');
 const dated=appraisal(current,Date.parse('2026-12-09T00:00:00Z'));
 if(dated.checkpoint_publication!=='AGED_HOLD')throw Error('DATE_POLICY');
 return {schema:'csoai.detached-staging-selftest/0.1',status:'PASS_HISTORICAL_FIXED_VECTORS',checkpoint_sha256:HEAD,checkpoint_sequence:current.sequence,source_revision:'a1e41afcf39abed35cc53ecfee18994fb4fcd709',verified_samples:verified,largest_body_bytes:Math.max(...fixture.samples.map(x=>x.length)),previous_checkpoint_proofs_rejected:stale,invalid_proof_resolver_calls:invalidResolverCalls,rollback_rejected:true,aged_fixture_checkpoint:'HOLD',historical_fresh_adapters:current.fresh,live_measurement_freshness:'NOT_ASSESSED',external_organisation_approval:'NOT_OBTAINED',scitt_external_registration:'NOT_OBTAINED',newRootSigning:'HOLD',paidAssuranceDelivery:'HOLD',production_authority:false,scope:'FIXED_PUBLIC_HISTORICAL_RESEARCH_VECTORS_ONLY_NOT_A_USER_SUPPLIED_PROOF_API_OR_CURRENT_ASSURANCE'};
}
