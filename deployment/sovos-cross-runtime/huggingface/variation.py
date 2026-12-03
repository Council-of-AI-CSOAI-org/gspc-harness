"""Bounded research variant: three synthetic independent source branches, all eight change masks."""
from rooted_capsule import node, checkpoint, verify_extension, canonical, sha

def variation(mask):
    if type(mask) is not int or not 0 <= mask <= 7: raise ValueError("mask")
    graph={}
    def add(kind,payload,parents=None):
        i,n=node(kind,payload.encode(),parents);graph[i]=n;return i
    method=add("method","variant evaluator")
    policy=add("policy","variant policy")
    runtime=add("runtime","variant runtime")
    def measure(s,label):
        m=add("measurement",label,{"source":s,"method":method,"policy":policy,"runtime":runtime})
        c=add("capsule",label,{"measurement":m})
        r=add("receiver",label,{"capsule":c,"runtime":runtime})
        return [s,m,c,r]
    original=[measure(add("source",f"source-{i}-old"),f"result-{i}-old") for i in range(3)]
    before=dict(graph); cp0=checkpoint(before,0)
    expected=[]; unchanged=[]
    for i,branch in enumerate(original):
        if mask & (1<<i):
            expected.extend(branch)
            new=add("source",f"source-{i}-new")
            measure(new,f"result-{i}-new")
            add("supersession",f"replace-{i}",{"previous":branch[0],"replacement":new})
        else: unchanged.extend(branch)
    cp1=checkpoint(graph,1,sha(canonical(cp0)))
    assert cp1["held"]==sorted(expected) and not set(unchanged)&set(cp1["held"])
    assert verify_extension(before,cp0,graph,cp1)
    return {"schema":"csoai.synthetic-root-pattern/0.1","mask":mask,"before":before,"after":graph,
            "initial_checkpoint":cp0,"next_checkpoint":cp1,"changed_sources":len(expected)//4,
            "held_capsules":len(expected)//4,"unaffected_capsules":len(unchanged)//4,
            "oracle_matches":True,"deployment_authority":False}
