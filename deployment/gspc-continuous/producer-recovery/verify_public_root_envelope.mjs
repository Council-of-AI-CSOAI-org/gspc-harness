// Exact existing public-root-v1 rule, pin from cardVerify.ts at Council master 8f4dc8b.
// This checks public data only. No private keys or production root writer.
import {readFileSync} from 'node:fs';
import {createPublicKey,verify,createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const H=b=>createHash('sha256').update(b).digest();
const pin='9367cf59be9cb72bbc9796adf056201ec1c58adfeaa13f83b2c5b754d6c20170';
const kid='did:web:csoai.org#board-attestation-1';
const raw=readFileSync(process.argv[2]),didRaw=readFileSync(process.argv[3]),root=JSON.parse(raw),did=JSON.parse(didRaw);
const d=did.verificationMethod.filter(v=>v.id===kid);
assert.equal(d.length,1);assert.equal(d[0].publicKeyJwk.kty,'OKP');assert.equal(d[0].publicKeyJwk.crv,'Ed25519');
assert.equal(Buffer.from(d[0].publicKeyJwk.x,'base64url').toString('hex'),pin);
const key=createPublicKey({key:Buffer.concat([Buffer.from('302a300506032b6570032100','hex'),Buffer.from(pin,'hex')]),format:'der',type:'spki'});
const fields=['kind','schema','as_of','merkle_root','card_count','did_intended'].sort();
function signature(r){
 if(r.did_intended!==kid||!fields.every(k=>Object.hasOwn(r,k)))return false;
 const msg=JSON.stringify(Object.fromEntries(fields.map(k=>[k,r[k]])));
 return verify(null,Buffer.from(msg),key,Buffer.from(r.sig_ed25519,'hex'));
}
function merkle(list){let a=list.map(x=>Buffer.from(x,'hex'));if(!a.length)return H(Buffer.alloc(0)).toString('hex');while(a.length>1){const n=[];for(let i=0;i<a.length;i+=2)n.push(H(Buffer.concat([a[i],a[i+1]??a[i]])));a=n}return a[0].toString('hex')}
function accept(r){return signature(r)&&Number.isSafeInteger(r.card_count)&&r.card_count===r.card_sha256.length&&r.card_sha256.every(x=>/^[a-f0-9]{64}$/.test(x))&&merkle(r.card_sha256)===r.merkle_root}
assert.equal(root.card_count,452);
const alt=[...root.card_sha256,...root.card_sha256.slice(-4)];
assert.equal(merkle(alt),root.merkle_root);
const expanded={...root,card_count:456,card_sha256:alt},wrongCount={...root,card_sha256:alt};
const controls={original_signature_verifies:signature(root),original_tree_and_count_verify:accept(root),altered_count_signature_rejected:!signature(expanded),duplicated_tail_same_count_rejected:!accept(wrongCount),duplicated_tail_updated_count_rejected:!accept(expanded),altered_root_signature_rejected:!signature({...root,merkle_root:'0'.repeat(64)}),missing_count_signature_rejected:!signature(Object.fromEntries(Object.entries(root).filter(([k])=>k!=='card_count')))};
assert.ok(Object.values(controls).every(Boolean));
console.log(JSON.stringify({schema:'csoai.public-root-signed-count-readback/0.1',root_body_sha256:H(raw).toString('hex'),did_body_sha256:H(didRaw).toString('hex'),pin_source:'https://github.com/CSOAI-ORG/councilof-ai/blob/8f4dc8bdd74bfe47fde8a372d665ba01e095afec/functions/_lib/cardVerify.ts',verifier_source:'https://github.com/CSOAI-ORG/councilof-ai/blob/8f4dc8bdd74bfe47fde8a372d665ba01e095afec/functions/_lib/publicRootVerify.ts',key_id:kid,pinned_key_matches_live_DID:true,controls,scope:'LOCAL_REPLAY_OF_EXISTING_SIGNED_PREIMAGE_AND_MERKLE_COUNT_RULE; NO_PRODUCTION_API_MUTATION_OR_PQ_ASSURANCE',production_authority:false},null,2));
