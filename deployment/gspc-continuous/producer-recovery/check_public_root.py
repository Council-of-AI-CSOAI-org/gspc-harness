"""Reproduce the already documented odd-duplication caveat on exact public commitments.
Separate candidate profile only. No issuer signature, modification or publication of a canonical root."""
import hashlib,json,struct,argparse
from pathlib import Path
from datetime import datetime,timezone
H=lambda b:hashlib.sha256(b).digest()
canon=lambda v:json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def legacy(ids):
    level=list(ids);assert level
    while len(level)>1:
        if len(level)%2:level.append(level[-1])
        level=[H(level[i]+level[i+1]) for i in range(0,len(level),2)]
    return level[0]
def candidate(ids):
    profile=b"csoai:public-card-occurrence-research:v1\0"
    leaves=[H(b"\x00"+profile+struct.pack(">Q",i)+v) for i,v in enumerate(ids)]
    def tree(a,b):
        if b-a==1:return leaves[a]
        k=1<<((b-a-1).bit_length()-1)
        return H(b"\x01"+tree(a,a+k)+tree(a+k,b))
    return tree(0,len(leaves))
def main():
    p=argparse.ArgumentParser();p.add_argument("source",type=Path);p.add_argument("output",type=Path);a=p.parse_args()
    raw=a.source.read_bytes();x=json.loads(raw);ids=[bytes.fromhex(v) for v in x["card_sha256"]];n=len(ids)
    assert n==x["card_count"] and n>1 and all(len(v)==32 for v in ids)
    assert legacy(ids).hex()==x["merkle_root"],"source root did not replay"
    # Extend the tail at the first odd level. This demonstrates root-only ambiguity,
    # not acceptance by the signed count-bound envelope or a verifier.
    k=n&-n
    assert n+k!=2*n,"power-of-two fixture has no such alias"
    alt=ids+ids[-k:]
    assert legacy(alt)==legacy(ids),"expected documented alias not reproduced"
    orig,counter=candidate(ids),candidate(alt)
    assert orig!=counter
    profile="csoai.public-card-occurrence-research/0.1"
    def checkpoint(v,r):return {"profile":profile,"log_id":"https://councilof.ai/api/root","tree_size":len(v),"position_bound_root":r.hex(),"source_body_sha256":H(raw).hex(),"authority":"NONE"}
    a1,a2=checkpoint(ids,orig),checkpoint(alt,counter)
    assert H(canon(a1))!=H(canon(a2))
    report={"schema":"csoai.public-root-structural-readback/0.1","observed_at":datetime.now(timezone.utc).isoformat(),"source":"https://councilof.ai/api/root","source_as_of":x.get("as_of"),"source_body_sha256":H(raw).hex(),"published_count":n,"unique_commitments":len(set(ids)),
    "legacy_root":legacy(ids).hex(),"legacy_replay_matches":True,"declared_caveat":x.get("tree_caveat"),
    "synthetic_tail_duplicate_count":k,"synthetic_alternate_count":len(alt),"legacy_root_only_alias_reproduced":True,
    "original_candidate":a1,"alternate_candidate":a2,"candidate_roots_distinct":True,"candidate_checkpoint_digests_distinct":True,"candidate_checkpoint_sha256":H(canon(a1)).hex(),
    "signed_envelope_acceptance_tested":False,"source_signature_verified":False,"production_authority":False,"scope":"PUBLIC_LEAF_DIGESTS_PLUS_SYNTHETIC_DUPLICATE_TAIL; NOT_A_HASH_COLLISION_OR_DEMONSTRATED_ACCEPTED_FORGERY"}
    a.output.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({k:report[k] for k in ("published_count","unique_commitments","synthetic_alternate_count","synthetic_tail_duplicate_count","legacy_replay_matches","legacy_root_only_alias_reproduced","candidate_roots_distinct","source_body_sha256")},indent=2))
if __name__=="__main__":main()
