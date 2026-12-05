"""Hourly bounded read-only monitor. Uses existing published Auto-EAT, not a new producer.
No external writes, arbitrary subject probing, signing, admission or training.
"""
import collections,datetime,gzip,hashlib,json,os,pathlib,re,shutil,subprocess,sys,tempfile,urllib.request,urllib.error
import churn_audit as c
P=pathlib.Path
ROOT=P(__file__).resolve().parent
BASE="https://api.github.com/repos/CSOAI-ORG/councilof-ai/commits/"
RAW="https://raw.githubusercontent.com/CSOAI-ORG/councilof-ai/"
REV=re.compile(r"[0-9a-f]{40}\Z")
FILES=("queue.jsonl","probed.json","cards-compact.json","status.json")
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kw):return None
op=urllib.request.build_opener(NoRedirect())
def get(url,limit):
 with op.open(urllib.request.Request(url,headers={"User-Agent":"CSOAI-research-churn/0.1","Accept":"application/json"}),timeout=12) as r:
  assert r.status==200
  b=r.read(limit+1)
 if len(b)>limit:raise ValueError("RESPONSE_LIMIT")
 return b
def ref(branch):
 x=c.strict_json(get(BASE+branch,2000000))
 s=x["sha"];assert REV.fullmatch(s)
 return s,x
def atomic_new(path,body):
 fd,temp=tempfile.mkstemp(dir=path.parent,prefix=".stage-")
 try:
  with os.fdopen(fd,"wb") as f:f.write(body);f.flush();os.fsync(f.fileno())
  try:os.link(temp,path)
  except FileExistsError:assert path.read_bytes()==body,"CONTENT_ADDRESSED_COLLISION"
 finally:os.unlink(temp)
def snapshot(tmp,rev):
 assert REV.fullmatch(rev)
 d=tmp/rev;d.mkdir(exist_ok=False)
 cache=ROOT/"cache"/(rev+".json.gz")
 frozen=ROOT/"restored"/rev
 if cache.exists():
  x=c.strict_json(gzip.decompress(cache.read_bytes()))
  for n in FILES:(d/n).write_bytes(x[n].encode())
 elif frozen.is_dir():
  for n in FILES:shutil.copyfile(frozen/n,d/n)
 else:
  for n in FILES:
   (d/n).write_bytes(get(RAW+rev+"/public/interop/auto-eat/"+n,5000000))
 r=c.snap(tmp,rev)
 if not cache.exists():
  payload={n:r["files"][n].decode() for n in FILES}
  atomic_new(cache,gzip.compress(c.enc(payload),mtime=0))
 return r
def main():
 for n in ("cache","reports"):(ROOT/n).mkdir(mode=0o700,exist_ok=True)
 size=sum(p.stat().st_size for n in ("cache","reports") for p in (ROOT/n).iterdir() if p.is_file())
 if size>512*1024**2 or shutil.disk_usage(ROOT).free<2*1024**3:raise ValueError("RESEARCH_RETENTION_OR_DISK_FLOOR")
 head,meta=ref("auto-eat-feed")
 parents=meta["parents"];assert len(parents)==1
 prior=parents[0]["sha"];assert REV.fullmatch(prior)
 master,_=ref("master")
 regraw=get(RAW+master+"/public/mechanism/frozen-live-comparison.json",4000000)
 reg=c.strict_json(regraw)
 pins=c.strict_json((ROOT/"receiver-code-pin.json").read_bytes())
 edge=P("/evac-bulk/gspc-continuous/receiver-20261203/edge")
 if not all(c.sha((edge/n).read_bytes())==digest for n,digest in pins.items()):raise ValueError("RECEIVER_CODE_REVIEW_REQUIRED")
 rr=c.strict_json(subprocess.check_output(["/usr/bin/node",str(ROOT/"live_receiver.mjs")],timeout=25))
 assert rr["production_authority"] is False
 with tempfile.TemporaryDirectory(dir=ROOT) as t:
  tmp=P(t);a=snapshot(tmp,prior);b=snapshot(tmp,head);delta=c.transition(a,b)
 # Time of the actual read, not a substitute measurement timestamp.
 now=datetime.datetime.now(datetime.timezone.utc)
 sources=reg["by_provision"];counts=collections.Counter(v["comparison"] for v in sources.values())
 assert dict(counts)==reg["counts"]
 fresh=0
 for v in sources.values():
  ts=(v.get("capture") or {}).get("fetched_at")
  if ts:
   stamp=datetime.datetime.fromisoformat(ts.replace("Z","+00:00"))
   fresh+=0<=(now-stamp).total_seconds()<=60
 # Store each unique input combination once. This is not a new source of truth.
 previous_reports=sorted((ROOT/"reports").glob("*.json"))
 last=c.strict_json(previous_reports[-1].read_bytes()) if previous_reports else None
 observed_new=(last is None or last["feed"]["revision"]!=head)
 feed={"revision":head,"parent":prior,"as_of":b["status"]["as_of"],"discovered":len(b["ids"]),"probed_identities":len(b["probes"]),"staged_surfaces":len(b["cards"]),"new_head_since_previous_audit":observed_new,"immediate_parent_delta":delta,"admission":"NOT_OBTAINED"}
 ident=c.sha(c.enc({"feed":head,"receiver":rr["receipt_sha256"],"regulatory":c.sha(regraw),"fresh_capture_count":fresh}))
 result={"schema":"csoai.continuous-frozen-fluid-readback/0.1","audit_id":ident,"audited_at":now.isoformat(),"feed":feed,"receiver":rr,"regulatory":{"revision":master,"source_sha256":c.sha(regraw),"source_as_of":reg["observed_at"],"provisions":len(sources),"counts":dict(counts),"within_60_second_target":fresh,"state":"REVIEW_REQUIRED","scope":"RECORDED_PUBLISHED_CAPTURES_NOT_LIVE_LAW_REACQUISITION"},"scope":"READ_ONLY_CHURN_OBSERVATION_NO_SUBJECT_REPROBE_NO_NEW_MEASUREMENT","production_authority":False}
 path=ROOT/"reports"/(str(rr["slot"])+"-"+ident+".json")
 if not path.exists():atomic_new(path,c.enc(result)+b"\n")
 else:assert c.strict_json(path.read_bytes())["audit_id"]==ident
 print(json.dumps({"state":"AUDITED","audit_id":ident,"feed":head,"discovered":feed["discovered"],"immediate_parent_new":delta["new_discoveries"],"receiver_slot":rr["slot"],"axes":len(rr["axis_reports"]),"adapters":len(rr["adapter_reports"]),"regulatory_rows":len(sources),"regulatory_within_target":fresh,"review_open":rr["review_open"],"authority":False,"report":path.name}))
if __name__=="__main__":
 try:main()
 except Exception as e:
  print(json.dumps({"state":"HOLD","reason":type(e).__name__,"http_status":getattr(e,"code",None),"production_authority":False}))
  sys.exit(1)
