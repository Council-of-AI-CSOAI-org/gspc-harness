"""Verify exact report exports and their observation commitment, fixed public lab only."""
import argparse, hashlib, json, re, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from datetime import datetime, timezone
BASE="https://gspc-continuous-research-20261203.nicholastempleman.workers.dev"
def get(path):
    req=urllib.request.Request(BASE+path,headers={"User-Agent":"CSOAI-report-readback/0.1","Cache-Control":"no-cache"})
    with urllib.request.urlopen(req,timeout=25) as r:
        assert r.status==200
        b=r.read(1000000)
        return b,r.headers
def sha(b):return hashlib.sha256(b).hexdigest()
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def main():
    p=argparse.ArgumentParser();p.add_argument("slot",type=int);p.add_argument("out",type=Path);a=p.parse_args()
    assert a.slot>0
    a.out.mkdir(parents=True,exist_ok=True)
    base="/api/reports/"+str(a.slot)
    mb,_=get(base);m=json.loads(mb);manifest=m["manifest"]
    assert m["binding"]=="COMMITTED_IN_OBSERVATION_RECEIPT" and manifest["slot"]==a.slot
    rb,rh=get("/api/receipt/"+str(a.slot));r=json.loads(rb)
    assert sha(rb)==m["receipt_sha256"]==rh["X-Receipt-SHA256"]
    assert r["report_manifest"]==manifest and r["trigger_kind"]=="SCHEDULED"
    entries=manifest["entries"];assert len(entries)==len({e["id"] for e in entries})==manifest["report_count"]==48
    assert sha(canon(entries))==manifest["root_sha256"]
    def verify(e):
        assert re.fullmatch(r"(axis|adapter)/[a-z0-9_-]+|index/capsules|summary",e["id"])
        b,h=get(base+"/"+e["id"]);x=json.loads(b)
        assert sha(b)==e["sha256"]==h["X-Report-SHA256"]
        assert h["X-Receipt-SHA256"]==m["receipt_sha256"]
        assert h["X-Report-Binding"]==m["binding"]
        assert x["id"]==e["id"] and x["slot"]==a.slot and x["new_measurement_performed"] is False
        return {"id":e["id"],"sha256":sha(b),"bytes":len(b),"report":x}
    with ThreadPoolExecutor(max_workers=4) as pool: results=list(pool.map(verify,entries))
    axes=[x for x in results if x["id"].startswith("axis/")];adapters=[x for x in results if x["id"].startswith("adapter/")]
    assert len(axes)==34 and len(adapters)==12
    idx=next(x["report"] for x in results if x["id"]=="index/capsules")
    assert idx["index"]["batch_total_reconciles"] and idx["index"]["batch_state_counts_reconcile"]
    assert idx["index"]["child_capsules_recomputed"] is False
    markdown,_=get(base+"/report.md")
    assert all(("### "+x["report"]["axis"]+"\n").encode() in markdown for x in axes)
    bundle,_=get(base+"/bundle");pack=json.loads(bundle)
    assert pack["manifest"]==manifest and pack["reports"]==[x["report"] for x in results]
    (a.out/"cloudflare-manifest.json").write_bytes(mb)
    (a.out/"cloudflare-receipt.json").write_bytes(rb)
    (a.out/"cloudflare-report.md").write_bytes(markdown)
    (a.out/"cloudflare-report-bundle.json").write_bytes(bundle)
    result={"schema":"csoai.gspc-report-live-readback/0.1","observed_at":datetime.now(timezone.utc).isoformat(),"slot":a.slot,"receipt_sha256":sha(rb),"report_root_sha256":manifest["root_sha256"],"exact_report_matches":len(results),"axis_reports":len(axes),"adapter_reports":len(adapters),"batch_count":idx["index"]["batch_count"],"index_publisher_capsules":idx["index"]["capsule_count_publisher_reported"],"batch_totals_reconciled":True,"new_model_measurements":r["new_model_measurements"],"state":r["state"],"scope":"FIRST_PARTY_LIVE_READBACK_NOT_EXTERNAL_ACCEPTANCE","rows":[{k:v for k,v in x.items() if k!="report"} for x in results]}
    (a.out/"cloudflare-readback.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k!="rows"},indent=2))
if __name__=="__main__":main()
