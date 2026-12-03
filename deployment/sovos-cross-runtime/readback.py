"""Read only fixed public research URLs; retain body hashes and observation timing."""
import hashlib,json,random,time,urllib.request
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
ENDPOINTS={
"cloudflare":"https://sovos-rooted-evidence-lab-20261203.nicholastempleman.workers.dev/evidence",
"huggingface":"https://nicholastempleman-sovos-rooted-evidence-lab.hf.space/evidence"}
def digest(b):return hashlib.sha256(b).hexdigest()
def main():
    expected=(ROOT/"reports/2026-12-03-rooted-evidence.json").read_bytes()
    rows=[]; order=list(ENDPOINTS)*10;random.Random(20261203).shuffle(order)
    for name in order:
        start=time.perf_counter()
        with urllib.request.urlopen(urllib.request.Request(ENDPOINTS[name],headers={"Cache-Control":"no-cache","User-Agent":"CSOAI-research-readback/0.1"}),timeout=30) as res:
            body=res.read(100000);status=res.status
        elapsed=round((time.perf_counter()-start)*1000,3)
        assert status==200 and body==expected,name
        rows.append({"environment":name,"http_status":status,"sha256":digest(body),"bytes":len(body),"elapsed_ms":elapsed,
          "observed_at":datetime.now(timezone.utc).isoformat()})
    print(json.dumps({"scope":"PUBLIC_SYNTHETIC_FIXTURE_READBACK","expected_sha256":digest(expected),
        "rows":rows,"live_matching_reads":len(rows),"production_authority":False,
        "external_independent_review":"NOT_OBSERVED","timing_note":"Client-observed HTTPS latency; not compute-only performance."},indent=2))
if __name__=="__main__": main()
