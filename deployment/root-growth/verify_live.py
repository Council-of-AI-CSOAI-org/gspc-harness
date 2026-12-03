"""Independent Python reconstruction of the ordered tree from pinned fixture nodes.
No production claims. Fetch only the fixed public lab endpoint."""
import hashlib,json,sys,urllib.request
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"tools"),str(ROOT/"deployment/sovos-cross-runtime/huggingface")]
from variation import variation
URL="https://sovos-rust-root-growth-lab.nicholastempleman.workers.dev"
def h(b):return hashlib.sha256(b).digest()
def mth(leaves):
    if not leaves:return h(b"")
    if len(leaves)==1:return h(b"\x00"+leaves[0])
    k=1<<((len(leaves)-1).bit_length()-1)
    return h(b"\x01"+mth(leaves[:k])+mth(leaves[k:]))
def subproof(m,leaves,complete=True):
    if m==len(leaves):return [] if complete else [mth(leaves)]
    k=1<<((len(leaves)-1).bit_length()-1)
    if m<=k:return subproof(m,leaves[:k],complete)+[mth(leaves[k:])]
    return subproof(m-k,leaves[k:],False)+[mth(leaves[:k])]
def incl(index,leaves):
    if len(leaves)==1:return []
    k=1<<((len(leaves)-1).bit_length()-1)
    if index<k:return incl(index,leaves[:k])+[mth(leaves[k:])]
    return incl(index-k,leaves[k:])+[mth(leaves[:k])]
def get(path):
    with urllib.request.urlopen(urllib.request.Request(URL+path,headers={"User-Agent":"CSOAI-research-readback/0.1","Cache-Control":"no-cache"}),timeout=30) as r:
        assert r.status==200
        return r.read(100000)
rows=[]
for i in range(8):
    expected=variation(i)
    b=(json.dumps(expected,sort_keys=True,indent=2)+"\n").encode()
    got=get(f"/variant/{i}");assert got==b
    growth=get(f"/growth/{i}"); g=json.loads(growth)
    old=[bytes.fromhex(x) for x in sorted(expected["before"])]
    new=old+[bytes.fromhex(x) for x in sorted(set(expected["after"])-set(expected["before"]))]
    assert g["old_log_root"]==mth(old).hex() and g["new_log_root"]==mth(new).hex()
    assert g["consistency_proof_hex"]==b"".join(subproof(len(old),new)).hex()
    assert g["inclusion_proof_hex"]==b"".join(incl(0,new)).hex()
    assert g["leaf_hex"]==old[0].hex() and g["graph_sha256"]==h(b).hex()
    assert all(g[k] is True for k in ("valid_consistency","valid_inclusion","altered_history_rejected","altered_leaf_rejected"))
    assert g["deployment_authority"] is False
    rows.append({"mask":i,"old_count":len(old),"new_count":len(new),"graph_sha256":h(got).hex(),
        "growth_response_sha256":h(growth).hex(),"consistency_proof_bytes":g["consistency_proof_bytes"],
        "inclusion_proof_bytes":g["inclusion_proof_bytes"],"old_root":g["old_log_root"],"new_root":g["new_log_root"],"observed_at":datetime.now(timezone.utc).isoformat()})
print(json.dumps({"scope":"SYNTHETIC_RESEARCH","rust_wasm_live_reads":16,"python_independent_algorithm_matches":8,"rows":rows,"deployment_authority":False},indent=2))
