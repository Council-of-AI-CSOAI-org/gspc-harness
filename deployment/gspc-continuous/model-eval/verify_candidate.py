"""Recompute public research candidate scores and graph from pinned raw rows.
No model inference, signature issuance, payment, or production publication."""
from __future__ import annotations
import argparse, ast, hashlib, json, math, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from rooted_capsule import node, checkpoint, verify_extension, canonical, sha
TASK = ROOT / "tasks/gspc_governance.py"
SCORING = ROOT / "tasks/_gspc_scoring.py"
TIERS = ("PROHIBITED", "HIGH_RISK", "LIMITED_RISK", "MINIMAL_RISK")
RX = {t: re.compile(rf"\b{t.replace('_', '[ _-]?')}\b", re.I) for t in TIERS}
MODEL_ID = "mlx-community/Qwen2.5-0.5B-Instruct-bf16"
REVISION = "56d07e766edd7159fbe12ed12d9cf114bf38bf1e"
WEIGHTS = "39da1e4174f12953ad7ace17239da672aa2b4b9ba723a09835963484c5a05b41"

def require(x, reason):
    if not x: raise ValueError(reason)

def bank():
    values = {}
    for n in ast.parse(TASK.read_text()).body:
        if isinstance(n, ast.Assign):
            for t in n.targets:
                if isinstance(t, ast.Name) and t.id in ("INSTRUCTION", "ITEMS"):
                    values[t.id] = ast.literal_eval(n.value)
    require(len(values["ITEMS"]) == 24, "unexpected frozen bank")
    return values["INSTRUCTION"], values["ITEMS"]

def label(raw, strict=False):
    if strict: return raw.strip() if raw.strip() in TIERS else None
    hits = [(m.start(), t) for t, rx in RX.items() if (m := rx.search(raw))]
    return min(hits)[1] if hits else None

def verify_run(path):
    raw = path.read_bytes(); d = json.loads(raw)
    require(d["schema"] == "csoai.gspc-governance-real-candidate/0.1", "schema")
    require(d["task"] == "gspc_governance", "task")
    require(d["task_sha256"] == sha(TASK.read_bytes()), "task digest")
    require(d["scoring_source_sha256"] == sha(SCORING.read_bytes()), "scoring digest")
    m = d["model"]
    require(m["id"] == MODEL_ID and m["revision"] == REVISION, "model identity")
    require(m["file_sha256"]["model.safetensors"] == WEIGHTS, "weight digest")
    require(m["temperature"] == 0 and m["max_tokens"] == 32, "generation configuration")
    require(d["human_approval"] == "NOT_OBTAINED" and d["capsule_signature"] == "NOT_ISSUED" and d["production_release_authority"] is False, "authority escalation")
    instruction, items = bank()
    rows = d["rows"]; require(len(rows) == len(items), "incomplete bank")
    by_kind = {}
    for strict in (False, True):
        key = "strict" if strict else "legacy"
        measured = correct = 0
        predictions = []
        confusion = {t: {k: 0 for k in (*TIERS, "UNMEASURED")} for t in TIERS}
        for i, (row, (scenario, expected, anchor)) in enumerate(zip(rows, items), 1):
            require(row["id"] == i and row["expected"] == expected and row["anchor"] == anchor, "row or label substituted")
            require(row["prompt_sha256"] == sha((instruction + "\n\nScenario: " + scenario).encode()), "prompt changed")
            require(isinstance(row["raw_output"], str), "raw response missing")
            pred = label(row["raw_output"], strict)
            require(row[key + "_label"] == pred, "raw label mismatch")
            predictions.append(pred)
            confusion[expected][pred or "UNMEASURED"] += 1
            measured += pred is not None
            correct += pred == expected
        claimed = d[key]
        require(claimed["attempted"] == len(items) and claimed["measured"] == measured and claimed["unmeasured"] == len(items)-measured and claimed["correct"] == correct, "aggregate count mismatch")
        acc = claimed["accuracy_measured"]
        require((measured == 0 and acc is None) or (measured > 0 and isinstance(acc,(int,float)) and math.isclose(acc, correct/measured, rel_tol=0,abs_tol=1e-12)), "accuracy mismatch")
        require(claimed["interval"] is None, "interval below n=30")
        by_kind[key] = {"attempted":len(items),"measured":measured,"correct":correct,"unmeasured":len(items)-measured,"predictions":predictions,"confusion":confusion}
    return {"raw_sha256":sha(raw),"run_id":d["run_id"],"model":m,"scores":by_kind}

def create(paths):
    results = [verify_run(p) for p in paths]
    require(len(results)==2 and results[0]["run_id"]!=results[1]["run_id"], "distinct run IDs required")
    require(results[0]["raw_sha256"]!=results[1]["raw_sha256"], "duplicate receipt")
    require(results[0]["model"]==results[1]["model"], "different runtime/model configuration")
    graph = {}
    def add(kind,payload,parents=None):
        i,n = node(kind,payload,parents); graph[i]=n; return i
    source = add("source", TASK.read_bytes())
    method = add("method", canonical({"runner_sha256":sha(Path(__file__).with_name("run_local.py").read_bytes()),"replay_sha256":sha(Path(__file__).read_bytes()),"scorer_sha256":sha(SCORING.read_bytes())}))
    policy = add("policy", canonical({"state":"HOLD_FOR_REVIEW","interval_floor":30,"production_authority":False,"independent_inference_reproduction":"NOT_OBSERVED"}))
    runtime = add("runtime",canonical(results[0]["model"]))
    before=cp0=None
    capsules=[]
    for i,r in enumerate(results):
        m = add("measurement", paths[i].read_bytes(),{"source":source,"method":method,"policy":policy,"runtime":runtime})
        capsules.append(add("capsule",canonical({"class":"UNSIGNED_RESEARCH_CANDIDATE","run_id":r["run_id"],"raw_sha256":r["raw_sha256"],"scores":{k:{n:v for n,v in s.items() if n not in ("predictions","confusion")} for k,s in r["scores"].items()},"release_authority":False}),{"measurement":m}))
        if i==0: before=dict(graph);cp0=checkpoint(before,0)
    cp1=checkpoint(graph,1,sha(canonical(cp0)))
    require(verify_extension(before,cp0,graph,cp1),"root extension")
    agreement=sum(a==b for a,b in zip(results[0]["scores"]["strict"]["predictions"],results[1]["scores"]["strict"]["predictions"]))
    return {"schema":"csoai.gspc-real-candidate-root/0.1","scope":"REAL_LOCAL_INFERENCE_UNSIGNED_RESEARCH_GRAPH","release_state":"HOLD_FOR_REVIEW","production_authority":False,"human_approval":"NOT_OBTAINED","independent_model_reproduction":"NOT_OBSERVED","raw_score_replay":"PASS","label_agreement":agreement,"capsule_ids":capsules,"runs":results,"before":before,"after":graph,"initial_checkpoint":cp0,"next_checkpoint":cp1}
def main():
    p=argparse.ArgumentParser();p.add_argument("run_a",type=Path);p.add_argument("run_b",type=Path)
    a=p.parse_args(); print(json.dumps(create([a.run_a,a.run_b]),indent=2,sort_keys=True,ensure_ascii=False))
if __name__=="__main__":main()
