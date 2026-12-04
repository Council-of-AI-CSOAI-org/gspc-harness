"""Bridge the already-verified archived report projection to the existing MEOK cache.

No new authority store, model inference, actual identity enrollment or production effect.
Host context and access callbacks are lab fixtures. "Current" means in the verified
historical snapshot being replayed, not fresh or applicable in the real world.
"""
import argparse, collections, hashlib, importlib.util, json, pathlib, re, sys, tempfile
PIN="fee33861233dec6b7e89dbbf91582c0016c9538dd257f796ab9cef493fe1bebc"
HEX=re.compile("[0-9a-f]{64}")
def digest(b):return hashlib.sha256(b).hexdigest()
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
def load(path):
 assert digest(path.read_bytes())==PIN,"UPSTREAM_SOURCE_PIN"
 spec=importlib.util.spec_from_file_location("pinned_memory_venturi",path)
 mod=importlib.util.module_from_spec(spec);sys.modules[spec.name]=mod;spec.loader.exec_module(mod)
 return mod
def run(m,inputs):
 assert inputs["schema"]=="csoai.protective-reactive-bridge-input/0.1" and inputs["production_authority"] is False
 cycles=inputs["cycles"];assert 2<=len(cycles)<=24
 roster=sorted(e["id"] for e in cycles[0]["entries"]);assert len(roster)==len(set(roster))==48
 for i,c in enumerate(cycles):
  assert sorted(e["id"] for e in c["entries"])==roster
  assert all(HEX.fullmatch(c[k]) for k in ("receipt_sha256","previous_receipt_sha256","review_ledger_sha256","memory_checkpoint_sha256"))
  if i:assert c["slot"]==cycles[i-1]["slot"]+1 and c["previous_receipt_sha256"]==cycles[i-1]["receipt_sha256"]
  assert len(c["cases"])==c["review_open"] and all(x["state"]=="PENDING_QUALIFIED_REVIEW" for x in c["cases"])
  assert all(x["admission"]=="HOLD_NO_AUTHORITY" for x in c["entries"])
 worker=m.WorkerIdentity(*(["csoai-archived-report-projection-replay-v1"]*8))
 scenarios=[]
 for notified in (True,False):
  clock=[100.0];pins={};generation={};allowed=[True];active={}
  with tempfile.TemporaryDirectory() as t:
   path=str(pathlib.Path(t)/"cache.sqlite")
   def resolve(ctx,ids):return {i:m.SourceState(pins[i],True) for i in ids}
   def authorize(ctx,ids):return allowed[0] and ctx.tenant=="research" and ctx.principal=="fixture-reader"
   def cache_open():return m.RevisionBoundCache(path,resolve=resolve,authorise=authorize,clock=lambda:clock[0],max_entries=1024)
   c=cache_open();previous={};rows=[];case_ids=set()
   def request(e,complete=True):
    deps=tuple(sorted(["report:"+e["id"]]+["source:"+x for x in e["dependencies"]]))
    return m.Request(canon({"id":e["id"],"profile":"projection-digest-pair-v1"}),deps,worker,ttl_seconds=86400,dependency_closure_complete=complete)
   def get(e,complete=True):
    # Projection payload only. Current receipt/approval is NOT stored in this cache.
    req=request(e,complete);expected=canon({"id":e["id"],"observation_digest":e["observation_digest"],"appraisal_digest":e["appraisal_digest"]})
    r=c.run(m.HostContext("research","fixture-reader","lab-policy-v1",86400),req,compute=lambda _b,_p:expected,verify=lambda b:b==expected)
    assert r["payload"]==expected and r["authority_reused"] is False and r["canonical_gspc_admission"] is False and r["training_performed"] is False
    return r,req
   try:
    for idx,s in enumerate(cycles):
     clock[0]=100+900*idx
     for a in s["sources"]:
      assert a["observed"] and HEX.fullmatch(a["digest"]) and a["scope"]
      pins["source:"+a["source"]]=a["scope"]+":"+a["digest"]
     for e in s["entries"]:
      # Receipt-derived generation is reconstructed from history, not a new authoritative ledger.
      if idx==0 or e["recheck"]:generation[e["id"]]=s["slot"]
      pins["report:"+e["id"]]=digest(canon([e["observation_digest"],e["appraisal_digest"],generation[e["id"]]]))
     affected=tuple("report:"+e["id"] for e in s["entries"] if e["recheck"])
     invalidated=0
     if idx and notified:
      invalidated=c.invalidate_from_impact(tenant="research",affected=affected,truncated=False)["invalidated"]
     c.close();c=cache_open() # actual persistent SQLite recovery
     counts=collections.Counter();actual_fresh=set()
     for e in s["entries"]:
      result,req=get(e);revision={k:pins[k] for k in req.dependencies}
      expected_fresh=idx==0 or previous[e["id"]]!=revision or (notified and e["recheck"])
      expected="FRESH_RESULT" if expected_fresh else "REUSED_RESULT"
      assert result["state"]==expected,(s["slot"],e["id"],result["state"],expected)
      if result["state"]=="FRESH_RESULT":actual_fresh.add(e["id"])
      counts[result["state"]]+=1;previous[e["id"]]=revision
     if idx:
      assert {e["id"] for e in s["entries"] if e["recheck"]}<=actual_fresh
     current_ids={a["case_id"] for a in s["cases"]}
     assert case_ids<=current_ids,"review disappeared";case_ids=current_ids
     rows.append({"slot":s["slot"],"recheck":s["recheck_count"],"fresh_projection_replays":counts["FRESH_RESULT"],"cache_hits":counts["REUSED_RESULT"],"invalidated_entries":invalidated,"review_open_read_from_receipt":s["review_open"],"ledger_sha256":s["review_ledger_sha256"]})
    # Controls are separate from actual source observations.
    sample=cycles[-1]["entries"][0]
    controls={}
    def refuse(label,expected,fn):
     try:fn()
     except m.Refused as e:assert str(e)==expected,(label,e);controls[label]=expected;return
     raise AssertionError(label)
    allowed[0]=False;refuse("revoked_host_access","ACCESS_DENIED",lambda:get(sample));allowed[0]=True
    refuse("partial_dependency_closure","DEPENDENCY_COVERAGE_INCOMPLETE",lambda:get(sample,False))
    dep="source:"+sample["dependencies"][0];saved=pins.pop(dep)
    try:
     # A missing pin is not a valid resolver result.
     old=c.resolve;c.resolve=lambda ctx,ids:{i:m.SourceState(pins[i],True) for i in ids if i in pins}
     refuse("missing_source_pin","SOURCE_SNAPSHOT_INCOMPLETE",lambda:get(sample));c.resolve=old
    finally:pins[dep]=saved
    # Corrupt a cached payload, retain its original digest, require recomputation.
    r,_=get(sample);c.db.execute("UPDATE result_cache SET payload=? WHERE key=?",(b"corrupt",r["cache_key"]));c.db.commit()
    r,_=get(sample);assert r["corruption_rejected"] and r["state"]=="FRESH_RESULT";controls["tampered_cache"]="RECOMPUTED"
    scenarios.append({"mode":"DELIVERED_INVALIDATION" if notified else "LOST_INVALIDATION_RESOLVER_ONLY","rows":rows,"controls":controls,"checks":len(roster)*len(cycles),"final_case_count":len(case_ids)})
   finally:
    if not c.closed:c.close()
 return {"schema":"csoai.protective-reactive-bridge-replay/0.1","source_module_sha256":PIN,"scope":"ARCHIVED_RECEIPT_VERIFIED_PROJECTION_CACHE_LAB_NOT_LIVE_MEOK_AUTHORITY_OR_COMPLETE_PRODUCER_DAG","scenarios":scenarios,"projection_checks":sum(s["checks"] for s in scenarios),"production_authority":False}
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--upstream",type=pathlib.Path,required=True);p.add_argument("--input",type=pathlib.Path,required=True);p.add_argument("--input-sha256",required=True);p.add_argument("--out",type=pathlib.Path,required=True);a=p.parse_args()
 raw=a.input.read_bytes();assert digest(raw)==a.input_sha256
 r=run(load(a.upstream),json.loads(raw));r["input_sha256"]=digest(raw)
 with a.out.open("xb") as f:f.write(canon(r)+b"\n")
 print(json.dumps({"checks":r["projection_checks"],"scenarios":[{"mode":s["mode"],"rows":s["rows"],"controls":s["controls"]} for s in r["scenarios"]],"sha256":digest(a.out.read_bytes())},indent=2))
