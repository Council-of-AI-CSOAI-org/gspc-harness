"""Read-only review of the pinned charter/group references; not a legal or authority verdict."""
import hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
g=HERE/"upstream/governance"
def review():
    raw=(g/"constitutional-harness.json").read_bytes()
    m=json.loads((g/"charter-map.json").read_bytes())
    wg=json.loads((g/"working-groups.snapshot.json").read_bytes())
    o=json.loads((HERE/"evidence/public-observation.json").read_bytes())
    axes={x["axis"] for x in o["axes"]};mapped={x["axis"] for x in m["axes"]}
    group_axes={a for group in wg["groups"] for a in group["axes"]}
    articles={i for a in m["axes"] for i in a["articles"]}
    assert len(axes)==len(mapped)==len(m["axes"])==34
    assert axes==mapped and hashlib.sha256(raw).hexdigest()==m["charter_sha256"]
    assert len(wg["groups"])==7
    return {"axis_map_rows":34,"charter_digest_match":True,"working_group_axis_coverage":len(axes&group_axes),
        "axes_missing_from_pinned_group_snapshot":sorted(axes-group_axes),"unmapped_article_numbers":sorted(set(range(1,23))-articles),
        "noncanonical_group_axis_names":sorted(group_axes-axes),"scope":"REVIEW_CROSS_REFERENCE_NOT_COMPLIANCE"}
if __name__=="__main__":
    observed=review();prior=json.loads((HERE/"evidence/charter-audit.json").read_bytes())
    for k,v in observed.items():
        if k!="scope":assert prior[k]==v,k
    print(json.dumps(observed,indent=2))
