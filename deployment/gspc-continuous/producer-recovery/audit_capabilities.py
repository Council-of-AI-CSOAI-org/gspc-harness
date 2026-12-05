"""Bounded audit of the pinned first-party capability registry. No POST, payment or credentials."""
import argparse,concurrent.futures,hashlib,json,re,time,urllib.request,urllib.error,urllib.parse
from pathlib import Path
from datetime import datetime,timezone
PATTERN=re.compile(r"claim|reaction|watchdog|venturi|gspc|root|sovx|wrapper|charter|safe|risk|correction|a2a|capsule|receipt|regulat|layer-o|harness|model|capabilit|evidence|asset|manifest|health|interop|measurement",re.I)
BASE="https://councilof.ai"
H=lambda b:hashlib.sha256(b).hexdigest()
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**kw):return None
def now():return datetime.now(timezone.utc).isoformat()
def selected(registry):
    out=[]
    for x in registry["capabilities"]:
        p=x.get("probe") or {}
        if x.get("method")!="GET" or p.get("method")!="GET" or p.get("safe") is not True or not PATTERN.search(x["id"]):continue
        q=p.get("request");u=urllib.parse.urlsplit(q or "")
        assert isinstance(q,str) and q.startswith("/api/") and not u.netloc and not u.scheme and not u.fragment
        assert len(q)<500 and all(isinstance(s,int) and 100<=s<=599 for s in p["expect_status"])
        out.append({"id":x["id"],"request":q,"declared_lifecycle":x["lifecycle"],"expected_status":p["expect_status"],"payment":x.get("payment")})
    assert len(out)<=50 and len({x["id"] for x in out})==len(out)
    return out
def main():
    p=argparse.ArgumentParser();p.add_argument("registry",type=Path);p.add_argument("output",type=Path);a=p.parse_args()
    raw=a.registry.read_bytes();reg=json.loads(raw);items=selected(reg)
    def observe(x):
        start=time.monotonic();status=None;digest=None;size=None;truncated=False;error=None;ct=None
        req=urllib.request.Request(BASE+x["request"],headers={"User-Agent":"CSOAI-research-readback/0.1","Accept":"application/json","Cache-Control":"no-cache"},method="GET")
        try:
            op=urllib.request.build_opener(NoRedirect())
            try:r=op.open(req,timeout=10)
            except urllib.error.HTTPError as e:r=e
            with r:
                status=r.code;ct=r.headers.get("Content-Type");b=r.read(2_000_001)
                truncated=len(b)>2_000_000;size=len(b);digest=None if truncated else H(b)
        except Exception as e:error=type(e).__name__
        state="UNOBSERVABLE" if status is None else "STATUS_MATCH" if status in x["expected_status"] else "STATUS_MISMATCH"
        return {**x,"observed_at":now(),"http_status":status,"response_sha256":digest,"response_bytes":size,"body_truncated":truncated,"content_type":ct,"transport_error":error,"elapsed_ms":round(1000*(time.monotonic()-start),2),"state":state,"semantic_verification":"NOT_PERFORMED","settlement":"NOT_ATTEMPTED"}
    # Bounded concurrency and small inter-batch delay; no retries or unrestricted path input.
    results=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        for i in range(0,len(items),3):
            results.extend(pool.map(observe,items[i:i+3]));time.sleep(.35)
    counts={s:sum(x["state"]==s for x in results) for s in ("STATUS_MATCH","STATUS_MISMATCH","UNOBSERVABLE")}
    report={"schema":"csoai.endpoint-contract-readback/0.1","registry_sha256":H(raw),"registry_entries":len(reg["capabilities"]),"selected_safe_GET_probes":len(items),"observed_at":now(),"counts":counts,"rows":results,"scope":"HTTP_STATUS_CONTRACT_ONLY_NO_SEMANTIC_VERIFICATION_OR_PAYMENT","production_authority":False}
    a.output.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({"counts":counts,"selected":len(items),"mismatches":[(x["id"],x["expected_status"],x["http_status"],x["transport_error"]) for x in results if x["state"]!="STATUS_MATCH"]},indent=2))
if __name__=="__main__":main()
