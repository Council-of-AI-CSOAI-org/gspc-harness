"""Research-only content-addressed evidence DAG; no production signing or deployment authority."""
import argparse
import hashlib
import json
from collections import defaultdict, deque
from pathlib import Path
from document_lineage_gate import canonical, sha, H64

SCHEMA = "csoai.rooted-evidence-fixture/0.1"
PARENTS = {
    "source": {}, "method": {}, "policy": {}, "runtime": {},
    "measurement": {"source": "source", "method": "method", "policy": "policy", "runtime": "runtime"},
    "capsule": {"measurement": "measurement"},
    "receiver": {"capsule": "capsule", "runtime": "runtime"},
    "supersession": {"previous": "source", "replacement": "source"},
}
def identifier(node):
    return sha(b"csoai:root-node:v1\x00"+canonical(node))

def node(kind, payload, parents=None):
    n={"schema":SCHEMA,"kind":kind,"payload_sha256":sha(payload),"parents":parents or {}}
    return identifier(n), n

def merkle(ids):
    """Sorted distinct identifiers, domain-separated binary Merkle tree.
    Promote odd final node; includes count in checkpoint. Not a transparency log.
    """
    if not ids or len(set(ids)) != len(ids): raise ValueError("invalid Merkle set")
    level=[hashlib.sha256(b"\x00"+bytes.fromhex(i)).digest() for i in sorted(ids)]
    while len(level)>1:
        level=[hashlib.sha256(b"\x01"+level[i]+level[i+1]).digest()
               if i+1<len(level) else level[i] for i in range(0,len(level),2)]
    return level[0].hex()

def validate(graph):
    if not isinstance(graph,dict) or not graph or len(graph)>10000: raise ValueError("graph size")
    for i,n in graph.items():
        if not isinstance(n,dict) or set(n)!={"schema","kind","payload_sha256","parents"}:
            raise ValueError("node schema")
        if n["schema"]!=SCHEMA or n["kind"] not in PARENTS or identifier(n)!=i:
            raise ValueError("node ID or type")
        if not isinstance(n["payload_sha256"],str) or not H64.fullmatch(n["payload_sha256"]):
            raise ValueError("payload digest")
        expected=PARENTS[n["kind"]]
        if not isinstance(n["parents"],dict) or set(n["parents"])!=set(expected):
            raise ValueError("required parent roles")
        for role,p in n["parents"].items():
            if not isinstance(p,str) or p not in graph or graph[p]["kind"]!=expected[role]:
                raise ValueError("unresolved or wrongly typed parent")
        if n["kind"]=="supersession" and n["parents"]["previous"]==n["parents"]["replacement"]:
            raise ValueError("self supersession")
    # Source replacement lineage must not cycle or fork ambiguously in this bounded profile.
    supers={}
    for n in graph.values():
        if n["kind"]=="supersession":
            a,b=n["parents"]["previous"],n["parents"]["replacement"]
            if a in supers and supers[a]!=b: raise ValueError("ambiguous supersession")
            supers[a]=b
    for start in supers:
        seen=set();current=start
        while current in supers:
            if current in seen: raise ValueError("supersession cycle")
            seen.add(current);current=supers[current]
    return True

def affected(graph, seeds):
    validate(graph)
    if not set(seeds)<=set(graph): raise ValueError("unknown changed root")
    reverse=defaultdict(set)
    for i,n in graph.items():
        if n["kind"]=="supersession": continue
        for p in n["parents"].values(): reverse[p].add(i)
    seen=set(seeds); q=deque(seen)
    while q:
        for child in reverse[q.popleft()]-seen:
            seen.add(child); q.append(child)
    return sorted(seen)

def checkpoint(graph, sequence, previous=None):
    validate(graph)
    if type(sequence) is not int or sequence<0: raise ValueError("sequence")
    if (sequence==0 and previous is not None) or (sequence>0 and not isinstance(previous,str)):
        raise ValueError("predecessor")
    if previous is not None and not H64.fullmatch(previous): raise ValueError("predecessor digest")
    seeds={n["parents"]["previous"] for n in graph.values() if n["kind"]=="supersession"}
    held=affected(graph,seeds)
    return {"schema":"csoai.research-checkpoint/0.1","sequence":sequence,
        "previous_sha256":previous,"node_count":len(graph),"root":merkle(list(graph)),
        "held":held,"authority":"RESEARCH_ONLY_NO_RELEASE"}

def verify_extension(old_graph, old_cp, new_graph, new_cp):
    try:
        if old_cp!=checkpoint(old_graph,old_cp["sequence"],old_cp["previous_sha256"]):
            return False
        if any(new_graph.get(i)!=n for i,n in old_graph.items()): return False
        if new_cp!=checkpoint(new_graph,old_cp["sequence"]+1,sha(canonical(old_cp))):
            return False
        return set(old_cp["held"])<=set(new_cp["held"])
    except (ValueError,TypeError,KeyError,AttributeError):
        return False

def fixture(archive):
    """The archived receipt is a real source artifact; all graph relations are synthetic."""
    receipt=archive.read_bytes()
    parsed=json.loads(receipt)
    if parsed.get("status")!="PASS_INDEPENDENT_BODY_AND_DID_SIGNATURE":
        raise ValueError("expected archived verifier receipt")
    graph={}
    def add(kind,payload,parents=None):
        i,n=node(kind,payload,parents); graph[i]=n; return i
    src=add("source",receipt)
    other=add("source",b"synthetic unrelated data")
    method=add("method",b"synthetic evaluator v1")
    policy=add("policy",b"synthetic policy v1")
    runtime=add("runtime",b"synthetic runtime A")
    runtime2=add("runtime",b"synthetic receiver runtime B")
    def measure(s,version):
        m=add("measurement",version,{"source":s,"method":method,"policy":policy,"runtime":runtime})
        c=add("capsule",b"compact fixture",{"measurement":m})
        r=add("receiver",b"simulated receiver receipt",{"capsule":c,"runtime":runtime2})
        return m,c,r
    first=measure(src,b"synthetic result A")
    unrelated=measure(other,b"synthetic result B")
    before=dict(graph); cp0=checkpoint(before,0)
    revised=add("source",b"synthetic replacement of archived source reference")
    replacement=measure(revised,b"synthetic result A remeasurement")
    add("supersession",b"synthetic source replacement declaration",{"previous":src,"replacement":revised})
    hold=affected(graph,[src])
    cp1=checkpoint(graph,1,sha(canonical(cp0)))
    assert cp1["held"]==hold
    assert verify_extension(before,cp0,graph,cp1)
    assert set(hold)=={src,*first}
    assert not set(unrelated+replacement)&set(hold)
    return {"evidence_class":"ARCHIVED_RECEIPT_DIGEST_PLUS_SYNTHETIC_DAG",
        "source_receipt_sha256":sha(receipt),"before":before,"after":graph,
        "initial_checkpoint":cp0,"next_checkpoint":cp1,
        "metrics":{"initial_nodes":len(before),"extended_nodes":len(graph),
          "new_nodes":len(graph)-len(before),"held_nodes":len(hold),
          "held_capsules":sum(graph[x]["kind"]=="capsule" for x in hold),
          "unaffected_original_capsules":sum(n["kind"]=="capsule" and i not in hold for i,n in before.items()),
          "synthetic_receiver_receipts":sum(n["kind"]=="receiver" for n in graph.values()),
          "verified_independent_receivers":0},
        "production_issuer":"NOT_USED","human_approval":"NOT_OBTAINED","deployment_authority":False}

def main():
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True)
    p.add_argument("--output",type=Path);a=p.parse_args()
    text=json.dumps(fixture(a.receipt),sort_keys=True,indent=2)+"\n"
    if a.output: a.output.write_text(text)
    else: print(text,end="")
if __name__=="__main__": main()
