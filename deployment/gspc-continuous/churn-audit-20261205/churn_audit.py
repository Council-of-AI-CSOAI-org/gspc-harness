"""Frozen-to-fluid audit: existing first-party feed snapshots + verified receiver projections.
No network, signing, training, case closure or promotion of historical observations.
"""
import argparse,collections,datetime,hashlib,json,pathlib,re,sys
P=pathlib.Path
HASH=re.compile(r"[0-9a-f]{64}\Z")
REVS=["2d3cdd1f29e065197211cd9e2226525f4bd496cc","c888360dc302afcd0f31484407efdbbe3731a412","ae82337fecc33abe7c8ae5cbd82233288998b5af"]
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def need(ok,why):
 if not ok:raise ValueError(why)
def strict_json(raw):
 def pairs(items):
  d={}
  for k,v in items:
   need(k not in d,"DUPLICATE_JSON_KEY");d[k]=v
  return d
 return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError("NONFINITE")))
def snap(root,revision):
 d=root/revision
 files={n:(d/n).read_bytes() for n in ("queue.jsonl","probed.json","cards-compact.json","status.json")}
 s=strict_json(files["status.json"])
 for name in files:
  if name!="status.json":need(sha(files[name])==s["input_sha256"][name],"INPUT_HASH:"+name)
 rows=[strict_json(b) for b in files["queue.jsonl"].splitlines() if b.strip()]
 ids={}
 for x in rows:
  need(x["status"]=="DISCOVERED" and isinstance(x["kind"],str) and isinstance(x["id"],str),"QUEUE_STATE")
  key=x["kind"]+":"+x["id"];need(key not in ids,"DUPLICATE_DISCOVERY")
  ids[key]=x
 probes=strict_json(files["probed.json"]);need(isinstance(probes,list) and all(isinstance(x,str) for x in probes),"PROBE_TYPE")
 need(len(probes)==len(set(probes)) and set(probes)<=ids.keys(),"PROBE_ROSTER")
 cards=strict_json(files["cards-compact.json"])
 need(isinstance(cards,dict) and all(k.startswith("autoeat.") for k in cards),"CARD_ROSTER")
 need(len(rows)==s["queue_discovered_total"] and len(probes)==s["probed_total"] and len(cards)==s["atoms_staged"],"STATUS_COUNTS")
 counts=dict(collections.Counter(x["kind"] for x in rows))
 need(counts==s["discovered_by_kind"],"STATUS_KIND_COUNTS")
 need(s["signature_verification"]=="NOT_PERFORMED","UNEXPECTED_AUTHORITY")
 return {"revision":revision,"files":files,"status":s,"ids":ids,"probes":set(probes),"cards":cards,"counts":counts}
def transition(a,b):
 # Old queue bytes must be an exact prefix; a removal or rewrite is not silently treated as churn.
 need(b["files"]["queue.jsonl"].startswith(a["files"]["queue.jsonl"]),"FROZEN_PREFIX_CHANGED")
 need(a["ids"].keys()<=b["ids"].keys(),"DISCOVERY_REMOVED")
 need(all(b["ids"][k]==x for k,x in a["ids"].items()),"DISCOVERY_MUTATED")
 need(a["probes"]<=b["probes"],"PROBE_HISTORY_REMOVED")
 new=b["ids"].keys()-a["ids"].keys()
 probes=b["probes"]-a["probes"]
 oldcards=a["cards"];newcards=b["cards"]
 surfaces=[]
 for k in sorted(oldcards.keys()|newcards.keys()):
  p,q=oldcards.get(k),newcards.get(k)
  state="ADDED" if p is None else "REMOVED" if q is None else "UNCHANGED" if enc(p)==enc(q) else "CHANGED"
  surfaces.append({"surface":k,"state":state,"previous_sha256":sha(enc(p)) if p is not None else None,"current_sha256":sha(enc(q)) if q is not None else None,"source_time":q.get("as_of") if q else None,"scope":"STAGED_PAYLOAD_CHANGE_NOT_SCIENTIFIC_RESULT"})
 return {"previous":a["revision"],"current":b["revision"],"previous_as_of":a["status"]["as_of"],"current_as_of":b["status"]["as_of"],"previous_count":len(a["ids"]),"current_count":len(b["ids"]),"unchanged_discoveries":len(a["ids"]),"new_discoveries":len(new),"removed_discoveries":0,"new_probe_identities":len(probes),"newly_discovered_probed":len(new&probes),"previously_probed_count_preserved":len(a["probes"]),"new_by_kind":dict(collections.Counter(b["ids"][k]["kind"] for k in sorted(new))),"queue_prefix_preserved":True,"surfaces":surfaces,"old_probe_outcomes_revalidated":0,"scope":"APPEND_ONLY_DISCOVERY_HISTORY_PROBE_ID_SET_AND_STAGED_SURFACE_DELTAS"}
def index_churn(root):
 names=["2026-11-30.json","2026-12-02.json","2026-12-03.json","index.json"]
 raw=[(root/"index"/n).read_bytes() for n in names];docs=[strict_json(x) for x in raw]
 out=[]
 for a,b,ar in zip(docs,docs[1:],raw):
  need(b["prev_index_sha256"]==sha(ar) and b["prev_index_root"]==a["index_root"] and b["prev_date"]==a["date"] and b["chain_seq"]==a["chain_seq"]+1,"INDEX_LINK")
  old={x["record_sha256"]:x for x in a["batches"]};new={x["record_sha256"]:x for x in b["batches"]}
  need(len(old)==len(a["batches"]) and len(new)==len(b["batches"]),"BATCH_DUPLICATES")
  unchanged=old.keys()&new.keys()
  need(all(old[k]["merkle_root"]==new[k]["merkle_root"] and old[k]["n_capsules"]==new[k]["n_capsules"] for k in unchanged),"BATCH_BINDING")
  out.append({"previous_date":a["date"],"current_date":b["date"],"unchanged_batches":len(unchanged),"added_batches":len(new.keys()-old.keys()),"removed_batches":len(old.keys()-new.keys()),"same_global_root":a["index_root"]==b["index_root"],"current_count":b["n_capsules_total"],"fresh":sum(x["state"]=="FRESH" for x in b["freshness"]["adapters"].values())})
 return out
def regulatory(root,asof):
 a=(root/"regulatory/prior.json").read_bytes();b=(root/"regulatory/current.json").read_bytes()
 x,y=strict_json(a),strict_json(b);old=x["by_provision"];new=y["by_provision"]
 need(len(old)==len(new)==417 and set(old)==set(new),"PROVISION_ROSTER")
 counts=collections.Counter(r["comparison"] for r in new.values());need(dict(counts)==y["counts"],"PROVISION_COUNTS")
 now=datetime.datetime.fromisoformat(asof.replace("Z","+00:00"))
 fresh=0
 for r in new.values():
  c=r.get("capture") or {};t=c.get("fetched_at")
  if t:
   ts=datetime.datetime.fromisoformat(t.replace("Z","+00:00"));fresh+=0<= (now-ts).total_seconds()<=60
 return {"provisions":len(new),"source_as_of":y["observed_at"],"report_reference_time":asof,"same_raw_report":a==b,"prior_sha256":sha(a),"current_sha256":sha(b),"changed_provision_projections":sum(enc(old[k])!=enc(new[k]) for k in old),"capture_comparisons":dict(counts),"within_60_second_target":fresh,"state":"REVIEW_REQUIRED","scope":"PUBLISHED_CAPTURE_COMPARISON_NOT_LIVE_REACQUISITION_OR_LEGAL_APPLICABILITY"}
def receiver(root):
 raw=(root/"receiver/readback.json").read_bytes();d=strict_json(raw);need(d["production_authority"] is False,"RECEIVER_AUTHORITY")
 rows=d["cycles"];need(len(rows)==2 and rows[1]["slot"]==rows[0]["slot"]+1,"RECEIVER_WINDOW")
 for r in rows:
  need(len(r["axis_reports"])==34 and len({x["id"] for x in r["axis_reports"]})==34,"AXES")
  need(len(r["adapter_reports"])==12 and len({x["id"] for x in r["adapter_reports"]})==12,"ADAPTERS")
  need(r["review_open"]==48,"REVIEW_ROSTER")
 return {"input_sha256":sha(raw),"cycles":rows,"scope":"UPSTREAM_RECEIPT_REPLAY_EXPORTED_PROJECTIONS_NO_NEW_INFERENCE"}
def audit(root):
 # Import the exact original G2 function with its pinned held-list; never use missing-list fallback.
 sys.path.insert(0,str(root/"auto-eat"))
 import g2_gate as g
 need(sha((root/"auto-eat/g2_gate.py").read_bytes())=="23413e723b92fd5d45bc485dc1176749a8e7f55ca31d6caf451112a02ffb91a2","G2_PIN")
 heldraw=(root/"auto-eat/runpod_gspc_held_cells.json").read_bytes()
 need(sha(heldraw)=="054efacf04634c2cf4c264446d9543937c4dda8573f296f3fba236f2e9e78a3e","HELD_LIST_PIN")
 held=strict_json(heldraw)["cells"];need(isinstance(held,list),"HELD_LIST")
 snapshots=[snap(root,r) for r in REVS];ts=[transition(a,b) for a,b in zip(snapshots,snapshots[1:])]
 cur=snapshots[-1];gates=[{"surface":k,"state":"HOLD" if (r:=g.g2_reasons(k,p,held)) else "G2_CANDIDATE_ONLY","reasons":r} for k,p in sorted(cur["cards"].items())]
 need(all(x["state"]=="HOLD" for x in gates),"UNEXPECTED_G2_ELIGIBILITY")
 return {"schema":"csoai.frozen-fluid-churn-audit/0.1","feed_snapshots":[{"revision":x["revision"],"as_of":x["status"]["as_of"],"discovered":len(x["ids"]),"probe_identities":len(x["probes"]),"surface_count":len(x["cards"]),"input_sha256":{k:sha(v) for k,v in x["files"].items()}} for x in snapshots],"feed_transitions":ts,"g2_results":gates,"index_transitions":index_churn(root),"regulatory":regulatory(root,cur["status"]["as_of"]),"receiver":receiver(root),"admission":"NOT_OBTAINED","production_authority":False,"scope":"FROZEN_PUBLIC_INPUT_REPLAY_AND_FLUID_DELTAS_NOT_COMPLETE_POPULATION_REPROBE_OR_NEW_GSPC_MEASUREMENTS"}
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("root",type=P);a=p.parse_args();r=audit(a.root);print(json.dumps(r,indent=2,sort_keys=True))
