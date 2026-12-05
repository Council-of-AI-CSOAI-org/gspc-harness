"""Recover existing self-parity measurements as unsigned, bounded candidate records.
Run with pinned self_parity.py on PYTHONPATH. Never signs, stamps, pays or publishes.
"""
import argparse, collections, concurrent.futures, hashlib, json, pathlib, re, sys, time
import threading, urllib.parse, urllib.request, urllib.error
import self_parity as s
EXPECTED="c056ea331d8899aeada62d44aaeff8839d5cc29e59384f95cc5998830dcb6452"
HOSTS={"councilof.ai","csoai.org","pypi.org","registry.npmjs.org","huggingface.co",
"registry.modelcontextprotocol.io","registry.smithery.ai","glama.ai","api.pulsemcp.com",
"mcp.so","mcpizy.com","api.cdp.coinbase.com","facilitator.payai.network","402index.io",
"www.x402scan.com","x402.org","api.github.com","www.agentindex.ai","a2aregistry.org","developers.circle.com"}
class SameHostRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        a,b=urllib.parse.urlsplit(req.full_url),urllib.parse.urlsplit(newurl)
        if b.scheme!="https" or a.hostname!=b.hostname or b.username or b.password or b.port not in (None,443):
            raise urllib.error.HTTPError(req.full_url,code,"redirect not allowed",headers,fp)
        return super().redirect_request(req,fp,code,msg,headers,newurl)
class BoundedHttp(s.Http):
    locks=collections.defaultdict(threading.Lock)
    last_shared={}
    lock_guard=threading.Lock()
    def __init__(self,max_calls,seconds):
        super().__init__(timeout=6,opener=urllib.request.build_opener(SameHostRedirect()))
        self.deadline=time.monotonic()+seconds;self.max_calls=max_calls;self.wire_attempts=0;self.exhausted=False;self.blocked=0
    def _wait(self,host):
        with self.lock_guard: lock=self.locks[host]
        with lock:
            delay=self.min_interval-(time.monotonic()-self.last_shared.get(host,0))
            if delay>0:time.sleep(delay)
            self.last_shared[host]=time.monotonic()
    def _once(self,url,method,data,headers):
        p=urllib.parse.urlsplit(url)
        allowed=p.scheme=="https" and p.hostname in HOSTS and not p.username and not p.password and p.port in (None,443)
        if method=="POST":
            try:allowed=allowed and p.hostname=="councilof.ai" and p.path.rstrip("/") in ("/mcp",) and json.loads(data).get("method") in ("initialize","tools/list")
            except Exception:allowed=False
        elif method!="GET":allowed=False
        reason=None
        if not allowed:self.blocked+=1;reason="RESEARCH_TRANSPORT_SCOPE_BLOCK"
        elif self.wire_attempts>=self.max_calls or time.monotonic()>=self.deadline:self.exhausted=True;reason="RESEARCH_BUDGET_EXHAUSTED"
        if reason:
            return s.Resp(url=url,final_url=url,method=method,status=None,content_type="",body=b"",sha256=s.sha(b""),n_bytes=0,fetched_at=s.utcnow(),error=reason,headers={})
        self.wire_attempts+=1
        return super()._once(url,method,data,headers)
    def get(self,url,robots=False,headers=None,retries=0,note=None):
        # No retry storm; the collection records failures and has a strict attempt budget.
        return super().get(url,robots=robots,headers=headers,retries=0,note=note)
def write_once(path,value):
    path=pathlib.Path(path)
    with path.open("x",encoding="utf8") as f:json.dump(value,f,ensure_ascii=False,sort_keys=True,indent=2);f.write("\n")
def tasks(cat):
    def pages_so():
        for i in range(1,81):yield f"https://mcp.so/sitemap.xml?section=servers&page={i}"
    pages_so.paged=True
    def pages_izy():yield "https://mcpizy.com/sitemap.xml"
    return [
      ("mcp-registry",("mcp-server",),lambda h:s.read_mcp_registry(h,cat)),
      ("smithery",("mcp-server",),lambda h:s.read_smithery(h,cat)),
      ("glama",("mcp-server",),lambda h:s.read_gated(h,"glama","Glama","https://glama.ai/api/mcp/v1/servers?query=csoai",("mcp-server",),"keyless API")),
      ("pulsemcp",("mcp-server",),lambda h:s.read_gated(h,"pulsemcp","PulseMCP","https://api.pulsemcp.com/v0.1/servers?search=csoai",("mcp-server",),"keyless API")),
      ("mcp.so",("mcp-server",),lambda h:s.read_sitemap_presence(h,"mcp.so","mcp.so",pages_so,r"/servers/[^/]*(csoai|councilof|council-of-ai)","/servers/firecrawl-firecrawl",("mcp-server",),"bounded original sitemap reader")),
      ("mcpizy",("mcp-server",),lambda h:s.read_sitemap_presence(h,"mcpizy","MCPizy",pages_izy,r"/directory/[^/]*(csoai|councilof|council-of-ai|gspc)","/directory/fetch",("mcp-server",),"bounded original sitemap reader")),
      ("cdp-bazaar",("x402-door","x402-manifest"),lambda h:s.read_bazaar(h,cat,"cdp-bazaar","CDP Bazaar","https://api.cdp.coinbase.com/platform/v2/x402/discovery/resources",100)),
      ("payai-bazaar",("x402-door","x402-manifest"),lambda h:s.read_bazaar(h,cat,"payai-bazaar","PayAI Bazaar","https://facilitator.payai.network/discovery/resources",1000)),
      ("402index",("x402-door","x402-manifest"),lambda h:s.read_402index(h,cat)),
      ("x402scan",("x402-door","x402-manifest"),lambda h:s.read_gated(h,"x402scan","x402scan","https://www.x402scan.com/api/x402/registry/origin?origin="+urllib.parse.quote("https://councilof.ai"),("x402-door","x402-manifest"),"keyless API")),
      ("x402-ecosystem",("x402-manifest",),lambda h:s.read_x402_ecosystem(h,cat)),
      ("agentindex",("a2a-agent-card",),lambda h:s.read_agentindex(h,cat)),
      ("a2aregistry",("a2a-agent-card",),lambda h:s.read_a2aregistry(h,cat)),
      ("circle",(),lambda h:s.read_circle(h,cat))]
def main():
    p=argparse.ArgumentParser();p.add_argument("out",type=pathlib.Path);p.add_argument("--baseline",type=pathlib.Path,required=True);a=p.parse_args()
    assert hashlib.sha256(pathlib.Path(s.__file__).read_bytes()).hexdigest()==EXPECTED
    a.out.mkdir(mode=0o700,parents=True,exist_ok=False)
    # A prior catalogue is an explicitly historical reference, never relabelled fresh.
    raw=a.baseline.read_bytes();baseline=json.loads(raw);cat=baseline["offerings"];assert baseline["schema"]==s.SCHEMA_CATALOG
    write_once(a.out/"baseline.json",{"sha256":s.sha(raw),"as_of":baseline["as_of"],"offerings":len(cat),"scope":"HISTORICAL_COMPARISON_REFERENCE"})
    def collect(t):
        name,applies,fn=t;h=BoundedHttp(8,25);begin=s.utcnow()
        try:
            ix=fn(h)
            if h.exhausted or h.blocked or any(e.get("error")=="BODY_TRUNCATED" for e in h.log):
                if ix.get("read_state")=="COMPLETE":ix["read_state"]="PARTIAL"
                ix["notes"].append("Research transport budget/scope/truncation; no full population claim")
            reason="RETURNED"
        except Exception as e:
            ix=s.index(name,name,"UNREACHABLE",None,read_state="NOT_READ",applies=applies,notes=["Reader did not complete: "+type(e).__name__])
            reason="READER_FAILED"
        result={"id":name,"started_at":begin,"ended_at":s.utcnow(),"index":ix,"wire_attempts":h.wire_attempts,"budget_exhausted":h.exhausted,"blocked":h.blocked,"result":reason,"fetch_log":h.log,"production_authority":False}
        write_once(a.out/(name+".json"),result)
        print(json.dumps({"id":name,"openness":ix.get("openness"),"read_state":ix.get("read_state"),"wire_attempts":h.wire_attempts,"budget_exhausted":h.exhausted,"blocked":h.blocked,"n_our_listings":len(ix["listings"])}),flush=True)
        return result
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(collect,tasks(cat)))
    ix=[r["index"] for r in results]
    cells=s.build_cells(cat,ix)
    # Compare to the historical catalogue only: no claim of present live parity.
    summary={"schema":"csoai.self-parity-bounded-recovery/0.1","as_of":s.utcnow(),"source_sha256":EXPECTED,"baseline_catalogue_sha256":s.sha(raw),"baseline_as_of":baseline["as_of"],"catalogue_current":False,
      "scope":"LIVE_EXTERNAL_INDEX_OBSERVATIONS_AGAINST_HISTORICAL_OWN_CATALOGUE","indices_observed":len(results),"index_states":[{"id":r["id"],"openness":r["index"]["openness"],"read_state":r["index"]["read_state"],"wire_attempts":r["wire_attempts"],"budget_exhausted":r["budget_exhausted"],"blocked":r["blocked"],"n_our_listings":len(r["index"]["listings"])} for r in results],
      "comparison_counts_historical_reference":s.counts(cells),"files":{x.name:{"sha256":s.sha(x.read_bytes()),"bytes":x.stat().st_size} for x in sorted(a.out.glob("*.json"))},"signing":"NOT_RUN","official_index_admission":"NOT_OBTAINED","production_authority":False}
    write_once(a.out/"candidate-summary.json",summary)
    print("COMPLETE_BOUNDED_CANDIDATE",s.sha((a.out/"candidate-summary.json").read_bytes()),flush=True)
if __name__=="__main__":main()
