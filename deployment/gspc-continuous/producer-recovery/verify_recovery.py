"""Replay the recovered self-parity candidate using the exact original source on PYTHONPATH."""
import argparse,hashlib,json
from pathlib import Path
import self_parity as s
from bounded_self_parity import EXPECTED
def main():
    p=argparse.ArgumentParser();p.add_argument("base",type=Path);a=p.parse_args()
    h=lambda b:hashlib.sha256(b).hexdigest()
    assert h(Path(s.__file__).read_bytes())==EXPECTED
    d=a.base/"bounded-indices-20261204";f=a.base/"fresh-catalogue-20261204"
    p1=json.loads((d/"candidate-summary.json").read_text());p2=json.loads((f/"candidate-summary.json").read_text())
    assert p1["source_sha256"]==p2["source_sha256"]==EXPECTED
    assert p2["index_candidate_sha256"]==h((d/"candidate-summary.json").read_bytes())
    for n,v in p1["files"].items():
        assert Path(n).name==n and n.endswith(".json")
        b=(d/n).read_bytes();assert h(b)==v["sha256"] and len(b)==v["bytes"]
    for n,k in [("catalogue.json","catalogue_sha256"),("fetch-log.json","fetch_log_sha256")]:
        assert h((f/n).read_bytes())==p2[k]
    cat=json.loads((f/"catalogue.json").read_text())["offerings"]
    indices=[json.loads((d/(i["id"]+".json")).read_text())["index"] for i in p1["index_states"]]
    cells=s.build_cells(cat,indices)
    assert cells==json.loads((f/"cells.json").read_text())
    assert s.counts(cells)==p2["comparison_counts"]
    incomplete={x["id"] for x in indices if x["read_state"]!="COMPLETE" or x["openness"]!="OPEN_DIRECTORY"}
    assert not any(c["state"]=="NOT_LISTED" and c["index"] in incomplete for c in cells)
    assert p2["official_index_admission"]=="NOT_OBTAINED" and p2["signing"]=="NOT_RUN"
    print(json.dumps({"schema":"csoai.self-parity-recovery-replay/0.1","files_verified":len(p1["files"])+3,"index_records":len(indices),"catalogue_offerings":len(cat),"cell_rows_recomputed":len(cells),"comparison_counts":s.counts(cells)["by_state"],"partial_not_listed_rejections":True,"source_sha256":EXPECTED,"scope":"REPLAY_FROM_SAVED_PUBLIC_PROJECTIONS_NOT_ORIGINAL_HTTP_BODY_RECONSTRUCTION","production_authority":False},indent=2))
if __name__=="__main__":main()
