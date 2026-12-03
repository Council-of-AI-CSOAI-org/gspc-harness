"""Recompute all eight synthetic source-change masks, compare public runtime bytes."""
import hashlib,json,sys,time,urllib.request
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"tools"),str(ROOT/"deployment/sovos-cross-runtime/huggingface")]
from variation import variation
ENDPOINTS={"cloudflare":"https://sovos-rooted-evidence-lab-20261203.nicholastempleman.workers.dev",
"huggingface":"https://nicholastempleman-sovos-rooted-evidence-lab.hf.space"}
def digest(b):return hashlib.sha256(b).hexdigest()
def main():
    rows=[]
    for mask in range(8):
        expected=(json.dumps(variation(mask),sort_keys=True,indent=2)+"\n").encode()
        graph=json.loads(expected)
        assert graph["held_capsules"]==mask.bit_count()
        assert graph["unaffected_capsules"]==3-mask.bit_count()
        for name,url in ENDPOINTS.items():
            start=time.perf_counter()
            with urllib.request.urlopen(urllib.request.Request(f"{url}/variant/{mask}",headers={"Cache-Control":"no-cache","User-Agent":"CSOAI-research-readback/0.1"}),timeout=30) as res:
                body=res.read(100000);status=res.status
            assert status==200 and body==expected,(name,mask)
            rows.append({"environment":name,"mask":mask,"held_capsules":graph["held_capsules"],
              "unaffected_capsules":graph["unaffected_capsules"],"sha256":digest(body),"bytes":len(body),
              "elapsed_ms":round((time.perf_counter()-start)*1000,3),"observed_at":datetime.now(timezone.utc).isoformat()})
    print(json.dumps({"scope":"SYNTHETIC_EXHAUSTIVE_THREE_SOURCE_CHANGE_MASKS",
        "masks":8,"live_matching_reads":len(rows),"rows":rows,"production_authority":False},indent=2))
if __name__=="__main__":main()
