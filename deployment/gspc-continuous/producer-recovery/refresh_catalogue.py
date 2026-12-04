"""Use the pinned existing self-parity collector, separate live catalogue from index observations."""
import argparse,hashlib,json,pathlib,collections
import self_parity as s
from bounded_self_parity import BoundedHttp,EXPECTED,write_once
def main():
    p=argparse.ArgumentParser();p.add_argument("out",type=pathlib.Path);p.add_argument("indices",type=pathlib.Path);a=p.parse_args()
    assert hashlib.sha256(pathlib.Path(s.__file__).read_bytes()).hexdigest()==EXPECTED
    a.out.mkdir(mode=0o700,parents=True,exist_ok=False)
    h=BoundedHttp(80,110)
    start=s.utcnow()
    try:
        rows,_=s.read_catalog(h)
    except Exception as e:
        write_once(a.out/"failure.json",{"state":"CATALOGUE_READER_FAILED","error_class":type(e).__name__,"started_at":start,"ended_at":s.utcnow(),"fetch_log":h.log,"production_authority":False})
        raise
    cat={"schema":s.SCHEMA_CATALOG,"as_of":s.utcnow(),"started_at":start,"offerings":rows,
         "scope":"LIVE_BOUNDED_CATALOGUE_OBSERVATIONS","transport_budget_exhausted":h.exhausted,"scope_blocks":h.blocked,
         "catalogue_reader_returned":True,"production_authority":False}
    write_once(a.out/"catalogue.json",cat)
    write_once(a.out/"fetch-log.json",h.log)
    prior=json.loads((a.indices/"candidate-summary.json").read_text())
    assert prior["official_index_admission"]=="NOT_OBTAINED" and prior["source_sha256"]==EXPECTED
    idx=[]
    for x in prior["index_states"]:
        fn=x["id"]+".json";raw=(a.indices/fn).read_bytes();assert s.sha(raw)==prior["files"][fn]["sha256"]
        idx.append(json.loads(raw)["index"])
    # Source observations are close in time, not an atomic snapshot. Do not upgrade partial indexes.
    cells=s.build_cells(rows,idx)
    summary={"schema":"csoai.self-parity-recovery-candidate/0.2","as_of":s.utcnow(),"source_sha256":EXPECTED,
      "catalogue_sha256":s.sha((a.out/"catalogue.json").read_bytes()),"fetch_log_sha256":s.sha((a.out/"fetch-log.json").read_bytes()),
      "index_candidate_sha256":s.sha((a.indices/"candidate-summary.json").read_bytes()),"index_observations_as_of":prior["as_of"],
      "catalogue_start":start,"catalogue_as_of":cat["as_of"],"catalogue_states":dict(collections.Counter(o["live_state"] for o in rows)),
      "catalogue_offerings":len(rows),"wire_attempts":h.wire_attempts,"transport_budget_exhausted":h.exhausted,"scope_blocks":h.blocked,
      "index_states":prior["index_states"],"comparison_counts":s.counts(cells),
      "scope":"LIVE_SEPARATELY_TIMED_PUBLIC_CATALOGUE_AND_DIRECTORY_OBSERVATIONS_NOT_ATOMIC_NOT_ADMITTED",
      "signing":"NOT_RUN","official_index_admission":"NOT_OBTAINED","production_authority":False}
    write_once(a.out/"candidate-summary.json",summary)
    write_once(a.out/"cells.json",cells)
    print(json.dumps(summary,indent=2),flush=True)
if __name__=="__main__":main()
