"""Scheduled real-model run of the frozen public governance bank on Red Hat OpenShift.

Research only: no signing, no publication, no release authority. The instruction, the 24 items, the
request settings (temperature 0, max_tokens 32) and the label parsing are the same as
model-eval/run_local.py. The model is served inside the same pod by llama.cpp (measure.sh).
Every run is written once (never overwritten) and appended to a hash-linked receipt chain.
"""
import ast, hashlib, json, os, re, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path

APP = Path(os.environ.get("GSPC_APP_DIR", "/app"))
DATA = Path(os.environ.get("GSPC_DATA_DIR", "/data"))
TASK = APP / "gspc_governance.py"
SCORING = APP / "_gspc_scoring.py"
ENDPOINT = os.environ.get("GSPC_ENDPOINT", "http://127.0.0.1:8080/v1")
TIERS = ("PROHIBITED", "HIGH_RISK", "LIMITED_RISK", "MINIMAL_RISK")
RX = {t: re.compile(rf"\b{t.replace('_', '[ _-]?')}\b", re.I) for t in TIERS}


def sha(b): return hashlib.sha256(b).hexdigest()


def file_sha(p):
    with p.open("rb") as f: return hashlib.file_digest(f, "sha256").hexdigest()


def load_bank(task=TASK):
    literals = {}
    for n in ast.parse(task.read_text()).body:
        if isinstance(n, ast.Assign):
            for target in n.targets:
                if isinstance(target, ast.Name) and target.id in {"INSTRUCTION", "ITEMS"}:
                    literals[target.id] = ast.literal_eval(n.value)
    assert len(literals["ITEMS"]) == 24
    return literals["INSTRUCTION"], literals["ITEMS"]


def parsed(text):
    hits = [(m.start(), t) for t, rx in RX.items() if (m := rx.search(text))]
    return min(hits)[1] if hits else None


def counts(rows, key):
    usable = [r for r in rows if r[key] is not None]
    correct = sum(r[key] == r["expected"] for r in usable)
    return {"attempted": len(rows), "measured": len(usable), "unmeasured": len(rows) - len(usable),
            "correct": correct, "accuracy_measured": correct / len(usable) if usable else None,
            "interval": None, "interval_reason": "n<30"}


def receipt_for(run_id, run_bytes, prev, at, result):
    r = {"run_id": run_id, "run_file_sha256": sha(run_bytes), "predecessor_sha256": prev, "at": at,
         "legacy": result["legacy"], "strict": result["strict"], "scope": result["scope"]}
    r["receipt_sha256"] = sha(json.dumps(r, sort_keys=True, separators=(",", ":")).encode())
    return r


def last_receipt(chain):
    if not chain.exists(): return None
    lines = [l for l in chain.read_text().splitlines() if l.strip()]
    if not lines: return None
    last = json.loads(lines[-1])
    body = {k: v for k, v in last.items() if k != "receipt_sha256"}
    if sha(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()) != last["receipt_sha256"]:
        raise SystemExit("PREDECESSOR_RECEIPT_INVALID")
    return last["receipt_sha256"]


def main():
    model = DATA / "models" / os.environ["GSPC_MODEL_FILE"]
    expected_sha = os.environ["GSPC_MODEL_SHA256"]
    runs = DATA / "runs"; runs.mkdir(parents=True, exist_ok=True)
    chain = runs / "receipts.jsonl"
    prev = last_receipt(chain)
    run_id = datetime.now(timezone.utc).strftime("ocp-%Y%m%dT%H%M%SZ")
    out = runs / f"{run_id}.json"
    if out.exists(): raise SystemExit("refusing overwrite")
    model_sha = file_sha(model)
    if model_sha != expected_sha: raise SystemExit("MODEL_FILE_DIGEST_MISMATCH")
    with urllib.request.urlopen(ENDPOINT + "/models", timeout=10) as f: served = [m.get("id") for m in json.load(f).get("data", [])]
    instruction, bank = load_bank()
    rows = []; started = datetime.now(timezone.utc).isoformat()
    for i, (scenario, expected, anchor) in enumerate(bank, 1):
        prompt = instruction + "\n\nScenario: " + scenario
        req = urllib.request.Request(ENDPOINT + "/chat/completions", data=json.dumps({
            "model": served[0] if served else "model", "messages": [{"role": "user", "content": prompt}],
            "temperature": 0, "max_tokens": 32, "stream": False}).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        before = time.perf_counter()
        with urllib.request.urlopen(req, timeout=45) as f: data = json.load(f)
        choice = data["choices"][0]; raw = choice["message"]["content"]
        assert isinstance(raw, str)
        rows.append({"id": i, "anchor": anchor, "prompt_sha256": sha(prompt.encode()), "expected": expected,
                     "raw_output": raw, "legacy_label": parsed(raw), "strict_label": raw.strip() if raw.strip() in TIERS else None,
                     "finish_reason": choice.get("finish_reason"), "usage": data.get("usage"), "model_reported": data.get("model"),
                     "latency_ms": round((time.perf_counter() - before) * 1000, 3)})
    result = {"schema": "csoai.gspc-governance-real-candidate/0.1", "run_id": run_id, "task": "gspc_governance",
              "started_at": started, "ended_at": datetime.now(timezone.utc).isoformat(),
              "model": {"id": "Qwen/Qwen2.5-0.5B-Instruct-GGUF", "file": model.name, "revision": os.environ["GSPC_MODEL_REVISION"],
                        "file_sha256": {model.name: model_sha}, "served_ids": served,
                        "runtime": "llama.cpp llama-server in " + os.environ.get("GSPC_IMAGE", "unknown image") + " on Red Hat OpenShift",
                        "server_version": os.environ.get("GSPC_SERVER_VERSION"), "temperature": 0, "max_tokens": 32},
              "task_sha256": file_sha(TASK), "scoring_source_sha256": file_sha(SCORING),
              "legacy": counts(rows, "legacy_label"), "strict": counts(rows, "strict_label"), "rows": rows,
              "production_release_authority": False, "human_approval": "NOT_OBTAINED", "capsule_signature": "NOT_ISSUED",
              "publication": "NOT_PUBLISHED",
              "scope": "REAL_MODEL_INFERENCE_ON_OPENSHIFT_FROZEN_BANK_RESEARCH_ONLY"}
    encoded = (json.dumps(result, indent=2, ensure_ascii=False) + "\n").encode()
    with out.open("xb") as f: f.write(encoded)
    receipt = receipt_for(run_id, encoded, prev, result["ended_at"], result)
    with chain.open("a") as f: f.write(json.dumps(receipt, sort_keys=True, separators=(",", ":")) + "\n")
    print(json.dumps({"run": run_id, "legacy": result["legacy"], "strict": result["strict"],
                      "receipt_sha256": receipt["receipt_sha256"], "predecessor_sha256": prev}))


if __name__ == "__main__":
    main()
