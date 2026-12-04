"""Exercise the existing MEOK Memory Venturi and SAFE evidence renderers.
Public axis observation bytes; synthetic dependency graph and host authorization.
No model calls, privileged effects, credentials, publication authority or learning.
"""
import argparse
import hashlib
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "upstream"))
from memory_venturi import HostContext, WorkerIdentity, SourceState, Request, RevisionBoundCache, Refused
import event
from render import otel, ocsf

PIN = "40d8bc913eea2d8cfa728e8833f6aecc6bb13186"
def canon(x): return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
def sha(x): return hashlib.sha256(x).hexdigest()
def load():
    raw = (HERE / "evidence/public-observation.json").read_bytes()
    o = json.loads(raw)
    assert set(o["integrity"]) == {"board", "corrections", "index", "proof"}
    assert all(v is True for v in o["integrity"].values())
    rows = sorted(o["axes"], key=lambda r: r["axis"])
    assert len(rows) == len({r["axis"] for r in rows}) == 34
    # Deliberately synthetic source graph, not inferred production lineage.
    axes = [r["axis"] for r in rows]
    deps = {a: ("axis:" + a, "group:" + str(i % 4), "crypto-policy") for i,a in enumerate(axes)}
    return raw, o, axes, deps

def run():
    raw, o, axes, deps = load()
    scenarios = [{"name":"single-"+a,"kind":"targeted","affected":["axis:"+a]} for a in axes]
    scenarios += [
        {"name":"group-change","kind":"targeted","affected":["group:0"]},
        {"name":"crypto-policy-rotation","kind":"targeted","affected":["crypto-policy"]},
        {"name":"lost-notification","kind":"resolver-only","affected":["group:1"]},
        {"name":"incomplete-impact","kind":"truncated","affected":["axis:"+axes[0]]},
        {"name":"other-tenant-isolation","kind":"other-tenant","affected":["crypto-policy"]},
        {"name":"revoked-authority","kind":"deny","affected":[]},
        {"name":"source-unavailable","kind":"not-current","affected":["group:2"]},
        {"name":"no-change","kind":"targeted","affected":[]},
        {"name":"partial-closure","kind":"closure","affected":[]},
    ]
    fixture_time=json.loads((HERE/"evidence/run-context.json").read_bytes())["fixture_recorded_at"]
    outcomes = []
    model = WorkerIdentity(*(["synthetic-pinned-worker"] * 8))
    for s in scenarios:
        revisions={x:"r1" for d in deps.values() for x in d}
        unavailable=set()
        access=True
        def resolve(ctx, ids): return {x:SourceState(revisions[x], x not in unavailable) for x in ids}
        def auth(ctx, ids): return access or ctx.tenant=="unaffected"
        def compute(body,pins): return canon({"request_sha256":sha(body),"pins":pins})
        def verify(body): return isinstance(json.loads(body),dict)
        def get(cache,tenant,axis,complete=True):
            ctx=HostContext(tenant,"research-reader","policy1",1000)
            req=Request(canon({"axis":axis,"source_snapshot":sha(raw)}),deps[axis],model,dependency_closure_complete=complete)
            try:
                r=cache.run(ctx,req,compute=compute,verify=verify)
                assert r["authority_reused"] is False and r["canonical_gspc_admission"] is False
                assert json.loads(r["payload"])["pins"] == {x:revisions[x] for x in sorted(deps[axis])}
                return r["state"]
            except Refused as e: return str(e)
        with tempfile.TemporaryDirectory() as t:
            c=RevisionBoundCache(str(Path(t)/"memory.db"),resolve=resolve,authorise=auth,clock=lambda:100.0)
            try:
                for tenant in ("target","unaffected"):
                    for a in axes: assert get(c,tenant,a)=="FRESH_RESULT"
                    for a in axes: assert get(c,tenant,a)=="REUSED_RESULT"
                k=s["kind"]; affected=set(s["affected"]); inv=0
                if k=="targeted":
                    inv=c.invalidate_from_impact(tenant="target",affected=tuple(s["affected"]),truncated=False)["invalidated"]
                elif k=="resolver-only":
                    for x in affected: revisions[x]="r2"
                elif k=="truncated":
                    inv=c.invalidate_from_impact(tenant="target",affected=tuple(s["affected"]),truncated=True)["invalidated"]
                elif k=="other-tenant":
                    inv=c.invalidate_from_impact(tenant="unaffected",affected=tuple(s["affected"]),truncated=False)["invalidated"]
                elif k=="deny": access=False
                elif k=="not-current": unavailable.update(affected)
                # Reopen the actual database to test persisted generations and access/source checks.
                c.close(); c=RevisionBoundCache(str(Path(t)/"memory.db"),resolve=resolve,authorise=auth,clock=lambda:100.0)
                target={a:get(c,"target",a,k!="closure") for a in axes}
                other={a:get(c,"unaffected",a) for a in axes}
                expected_target={};expected_other={}
                for a in axes:
                    hit=bool(set(deps[a])&affected)
                    exp=("ACCESS_DENIED" if k=="deny" else "DEPENDENCY_COVERAGE_INCOMPLETE" if k=="closure" else
                         "SOURCE_NOT_CURRENT" if k=="not-current" and hit else "FRESH_RESULT" if k=="truncated" or (k in ("targeted","resolver-only") and hit) else "REUSED_RESULT")
                    exp_other=("SOURCE_NOT_CURRENT" if k=="not-current" and hit else "FRESH_RESULT" if k in ("resolver-only","other-tenant") and hit else "REUSED_RESULT")
                    expected_target[a]=exp;expected_other[a]=exp_other
                def matches(t,o):return t==expected_target and o==expected_other
                assert matches(target,other)
                mutated=dict(target);mutated[axes[0]]="REUSED_RESULT" if target[axes[0]]!="REUSED_RESULT" else "FRESH_RESULT"
                assert not matches(mutated,other)
                outcomes.append({**s,"invalidated":inv,"target":target,"other":other,
                                 "target_counts":dict(sorted(Counter(target.values()).items())),
                                 "other_counts":dict(sorted(Counter(other.values()).items()))})
            finally:
                if not c.closed: c.close()
    # Additional real SQLite corruption / request-time invalidation tests.
    with tempfile.TemporaryDirectory() as t:
        path=str(Path(t)/"memory.db")
        c=RevisionBoundCache(path,resolve=lambda ctx,ids:{i:SourceState("r1",True) for i in ids},authorise=lambda ctx,ids:True,clock=lambda:100.0)
        ctx=HostContext("target","reader","p1",1000.0)
        req=Request(b"fixed",("s",),model)
        compute=lambda b,p: b'{"safe":true}'
        check=lambda b: json.loads(b)=={"safe":True}
        try:
            first=c.run(ctx,req,compute=compute,verify=check)
            c.db.execute("UPDATE result_cache SET payload=? WHERE key=?",(b'{"safe":false}',first["cache_key"]));c.db.commit()
            result=c.run(ctx,req,compute=compute,verify=check)
            assert result["corruption_rejected"] and result["state"]=="FRESH_RESULT"
            c.invalidate_from_impact(tenant="target",affected=("s",),truncated=False)
            def changed(b,p):
                c.invalidate_from_impact(tenant="target",affected=("s",),truncated=False)
                return compute(b,p)
            try:c.run(ctx,req,compute=changed,verify=check);raise AssertionError("in-flight result leaked")
            except Refused as e:assert str(e)=="INVALIDATED_DURING_COMPUTE"
            c.run(ctx,req,compute=compute,verify=check)
            def invalidating_check(b):
                c.invalidate_from_impact(tenant="target",affected=("s",),truncated=False)
                return check(b)
            try:c.run(ctx,req,compute=compute,verify=invalidating_check);raise AssertionError("in-flight hit leaked")
            except Refused as e:assert str(e)=="INVALIDATED_DURING_LOOKUP"
        finally:c.close()
    summary={"scenarios":len(outcomes),"axis_count":34,"two_tenant_post_change_checks":len(outcomes)*68,
             "targeted_single_axis_scenarios":34,"wrong_disposition_controls":len(outcomes),"corruption_rejected":True,"inflight_compute_refused":True,"inflight_lookup_refused":True,
             "stale_return_observed":0,"production_authority":False}
    # Existing SAFE event builder and renderers: one event per executed scenario.
    events=[]
    for r in outcomes:
        e=event.build(subject={"kind":"sandbox_run","locator":"urn:csoai:protective-memory:"+r["name"]},
          claim={"text":"Observed cache disposition matches declared fixture expectation","read_at":fixture_time,"source_sha256":sha(raw)},
          method={"id":"protective-memory-replay","version":"0.1","holder":"csoai","code_sha256":sha(Path(__file__).read_bytes())},
          declared={"scope":"synthetic dependency map","scenario":r["name"],"expected_checks":68},
          observed={"result_sha256":sha(canon(r)),"counts":r["target_counts"],"other_counts":r["other_counts"]},
          state="CONSISTENT",value=68,negative_control={"id":"wrong-state","expected":"REJECT","got":"REJECT"},
          limits=["Actual cache operations; synthetic host/source authorization and dependency graph; replay retains original fixture time","Not a new model measurement or an authority decision"])
        events.append(e)
    # A missing result must not be rendered as a numerical score.
    unknown=event.build(subject={"kind":"sandbox_run","locator":"urn:csoai:protective-memory:vendor-acquisition"},
          claim={"text":"External security vendor telemetry acquisition not observed","read_at":fixture_time},
          method={"id":"protective-memory-replay","version":"0.1","holder":"csoai"},declared={"expected":"authenticated acquisition"},
          observed={"state":"NOT_OBSERVED"},state="UNMEASURED",value=None,limits=["No vendor tenant or credentials were used"])
    events.append(unknown)
    # Real renderer guards reject malformed evidence.
    bad=dict(unknown,value=0);bad["event_id"]=event.compute_event_id(bad)
    for renderer in (otel.log_record,ocsf.render):
        try:renderer(bad);raise AssertionError("fabricated value accepted")
        except event.DoctrineError:pass
    ot=otel.render_batch(events);oc=[ocsf.render(e) for e in events]
    logs=ot["resourceLogs"][0]["scopeLogs"][0]["logRecords"]
    assert len(logs)==len(oc)==len(events)
    assert all(x["finding_info"]["uid"]==e["event_id"] for x,e in zip(oc,events))
    assert all(next(v["value"]["stringValue"] for v in x["attributes"] if v["key"]=="csoai.event_id")==e["event_id"] for x,e in zip(logs,events))
    assert not any(a["key"]=="gen_ai.evaluation.score.value" for a in logs[-1]["attributes"])
    assert "value" not in oc[-1]["unmapped"]["csoai"]
    # Hash-linked event history, distinct from the mutable derived cache and from production roots.
    head=None;chain=[]
    for i,e in enumerate(events):
        record={"sequence":i,"event_id":e["event_id"],"previous_sha256":head}
        head=sha(canon(record));chain.append({**record,"record_sha256":head})
    def check_chain(rows):
        prior=None
        for i,r in enumerate(rows):
            if r["sequence"]!=i or r["previous_sha256"]!=prior:return False
            x={k:v for k,v in r.items() if k!="record_sha256"}
            if sha(canon(x))!=r["record_sha256"]:return False
            prior=r["record_sha256"]
        return True
    assert check_chain(chain)
    altered=[dict(x) for x in chain];altered[0]["event_id"]="tampered";assert not check_chain(altered)
    report={"schema":"csoai.protective-memory-lab/0.1","scope":"PUBLIC_OBSERVATION_SYNTHETIC_DEPENDENCIES_ACTUAL_SQLITE_CACHE",
            "source_revision":PIN,"source_observation_sha256":sha(raw),"observed_at":o["observed_at"],
            "fixture_recorded_at":fixture_time,"source_integrity":o["integrity"],"source_state":o["state"],"axes":axes,"dependencies":deps,
            "summary":summary,"outcomes":outcomes,"events":events,"event_chain":chain,"event_head_sha256":head,
            "telemetry":{"otel_records":len(logs),"ocsf_records":len(oc),"missing_value_controls":2,
                         "vendor_ingestion":"NOT_RUN","event_history":"HASH_LINKED_NOT_SIGNED_OR_EXTERNALLY_WITNESSED"}}
    return report,ot,oc
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--out",type=Path,required=True);args=a.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    r,t,c=run()
    for n,v in (("report.json",r),("otel.json",t),("ocsf.json",c)):
        (args.out/n).write_bytes(canon(v)+b"\n")
    print(json.dumps({"summary":r["summary"],"telemetry":r["telemetry"],"report_sha256":sha((args.out/"report.json").read_bytes())},indent=2))
