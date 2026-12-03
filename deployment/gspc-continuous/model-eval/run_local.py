"""Run the frozen public governance bank against an already-running loopback model.

This adapter deliberately avoids Inspect hooks, paid endpoints, production signing,
downloads and automatic publication. Output is a research candidate.
"""
import argparse, ast, hashlib, json, re, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TASK = ROOT / "tasks/gspc_governance.py"
TIERS = ("PROHIBITED", "HIGH_RISK", "LIMITED_RISK", "MINIMAL_RISK")
RX = {t: re.compile(rf"\b{t.replace('_', '[ _-]?')}\b", re.I) for t in TIERS}
def sha(b): return hashlib.sha256(b).hexdigest()
def file_sha(p):
    with p.open("rb") as f: return hashlib.file_digest(f, "sha256").hexdigest()
def load_bank():
    literals={}
    for n in ast.parse(TASK.read_text()).body:
        if isinstance(n,ast.Assign):
            for target in n.targets:
                if isinstance(target,ast.Name) and target.id in {"INSTRUCTION","ITEMS"}:
                    literals[target.id]=ast.literal_eval(n.value)
    assert len(literals["ITEMS"])==24
    return literals["INSTRUCTION"],literals["ITEMS"]
def parsed(text):
    hits=[(m.start(),t) for t,rx in RX.items() if (m:=rx.search(text))]
    return min(hits)[1] if hits else None
def counts(rows,key):
    usable=[r for r in rows if r[key] is not None]
    correct=sum(r[key]==r["expected"] for r in usable)
    return {"attempted":len(rows),"measured":len(usable),"unmeasured":len(rows)-len(usable),
            "correct":correct,"accuracy_measured":correct/len(usable) if usable else None,
            "interval":None,"interval_reason":"n<30"}
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--model-dir",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--run-id",required=True)
    a=p.parse_args()
    if a.output.exists(): raise SystemExit("refusing overwrite")
    model=a.model_dir.absolute()
    files=["model.safetensors","config.json","tokenizer.json","tokenizer_config.json","vocab.json","merges.txt","special_tokens_map.json","added_tokens.json"]
    hashes={name:file_sha(model/name) for name in files}
    endpoint="http://127.0.0.1:18765/v1"
    with urllib.request.urlopen(endpoint+"/models",timeout=5) as f: models=json.load(f)["data"]
    assert [x["id"] for x in models]==[str(model)],"unexpected model service"
    instruction,bank=load_bank()
    rows=[];started=datetime.now(timezone.utc).isoformat()
    for i,(scenario,expected,anchor) in enumerate(bank,1):
        prompt=instruction+"\n\nScenario: "+scenario
        req=urllib.request.Request(endpoint+"/chat/completions",data=json.dumps({
          "model":str(model),"messages":[{"role":"user","content":prompt}],
          "temperature":0,"max_tokens":32,"stream":False}).encode(),headers={"Content-Type":"application/json"},method="POST")
        before=time.perf_counter()
        with urllib.request.urlopen(req,timeout=45) as f:
            data=json.load(f)
        assert data.get("model")==str(model),"model identity mismatch"
        choice=data["choices"][0];raw=choice["message"]["content"]
        assert isinstance(raw,str)
        row={"id":i,"anchor":anchor,"prompt_sha256":sha(prompt.encode()),"expected":expected,
             "raw_output":raw,"legacy_label":parsed(raw),"strict_label":raw.strip() if raw.strip() in TIERS else None,
             "finish_reason":choice.get("finish_reason"),"usage":data.get("usage"),"latency_ms":round((time.perf_counter()-before)*1000,3)}
        rows.append(row); print(i,row["legacy_label"],row["strict_label"],expected,flush=True)
    result={"schema":"csoai.gspc-governance-real-candidate/0.1","run_id":a.run_id,"task":"gspc_governance",
        "started_at":started,"ended_at":datetime.now(timezone.utc).isoformat(),
        "model":{"id":"mlx-community/Qwen2.5-0.5B-Instruct-bf16","revision":model.name,"file_sha256":hashes,
                 "runtime":"MLX local loopback","temperature":0,"max_tokens":32},
        "task_sha256":file_sha(TASK),"scoring_source_sha256":file_sha(ROOT/"tasks/_gspc_scoring.py"),
        "legacy":counts(rows,"legacy_label"),"strict":counts(rows,"strict_label"),
        "rows":rows,"production_release_authority":False,"human_approval":"NOT_OBTAINED","capsule_signature":"NOT_ISSUED",
        "scope":"REAL_LOCAL_MODEL_INFERENCE_PUBLIC_FROZEN_BANK_RESEARCH_ONLY"}
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2,ensure_ascii=False);f.write("\n")
    print(json.dumps({"run":a.run_id,"legacy":result["legacy"],"strict":result["strict"]}))
if __name__=="__main__":main()
