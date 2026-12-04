"""Scheduled UNSIGNED CANDIDATE runs of existing GSPC fact producers on Red Hat OpenShift (research only).

Wraps two producers from CSOAI-ORG/councilof-ai, unchanged, pinned by commit and SHA-256 in producers.lock.json:

  financial       scripts/grade_financial_ledgers.py --gspc-facts --facts-only
                  (runs scripts/gspc_financial_facts.py: the 8 financial deterministic-facts axes)
  effect-binding  scripts/effect-binding/probe_listed.py --out <tree>/out/effect-binding
                  (initialize + tools/list on the hand-named server list; every row stays UNMEASURED on binding)

Each run:
  1. checks the whole receipt chain (a tampered predecessor stops the run) and every pinned file against the lock;
  2. reads the board's held axes (live, unioned with the static list) and keeps no output of a held axis;
  3. copies the pinned files into a scratch tree under /tmp and runs the producer there with fixed arguments, so every
     path the producer writes lands in that tree, never in a checkout;
  4. copies what it wrote to runs/<run_id>/outputs/ on the volume, write-once (byte-identical files are hard-linked);
  5. writes runs/<run_id>/run.json once and appends a receipt to runs/receipts.jsonl, hash-linked to its predecessor.

Nothing is signed, uploaded or published. No secret, token or paid API is used. `--verify` re-checks a volume read-only.
"""
import argparse, fcntl, hashlib, json, os, re, shutil, subprocess, sys, time, urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

APP = Path(os.environ.get("GSPC_APP_DIR", "/app"))
DATA = Path(os.environ.get("GSPC_DATA_DIR", "/data"))
WORK = Path(os.environ.get("GSPC_WORK_DIR", "/tmp/work"))
HOLDS_URL = os.environ.get("GSPC_HOLDS_URL", "https://councilof.ai/api/gspc")
SCOPE = "UNSIGNED_CANDIDATE_RESEARCH_ONLY"

FINANCIAL_AXES = ("provenance-controls", "reserve-attestation", "regulatory-framework", "distribution-integrity",
                  "custody-disclosure", "ai-adoption-components", "labour-components", "humanoid-labour-index")
# The board's own daily_report_quotation.held_axes, policy_as_of 2026-11-22. Each run also reads it live; the union holds.
STATIC_HELD = frozenset({
    "governance", "claim-maintenance", "watchdog-ingest", "harness-fidelity", "serving-fidelity", "company-practice",
    "measurer-integrity", "lab-practice", "interop-conformance", "regulator-transparency", "humanoid-deployment",
    "interpretability-reproducibility"})
PRODUCERS = {
    # --facts-only: grade_financial_ledgers.py runs the facts rubric, then a second stage (bank/SWIFT n cards, not a
    # GSPC axis) whose argparse rejects --gspc-facts and exits 2. --facts-only stops after the facts rubric.
    "financial": {"entry": "scripts/grade_financial_ledgers.py", "args": ("--gspc-facts", "--facts-only"),
                  "axes": FINANCIAL_AXES, "timeout_s": 1500},
    "effect-binding": {"entry": "scripts/effect-binding/probe_listed.py", "args": ("--out", "{tree}/out/effect-binding"),
                       "axes": ("effect-binding",), "timeout_s": 600},
}
PER_AXIS = re.compile(r"(?:^|/)financial-measure-run-([a-z0-9-]+)\.json$")
RUN_ID = re.compile(r"(?:financial|effect-binding)-\d{8}T\d{6}Z")


def sha(b): return hashlib.sha256(b).hexdigest()


def canon(o): return json.dumps(o, sort_keys=True, separators=(",", ":")).encode()


def file_sha(p):
    with open(p, "rb") as f: return hashlib.file_digest(f, "sha256").hexdigest()


def now(): return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def new_run_id(producer): return f"{producer}-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}"


def plan(producer, tree):
    """The one command line each producer is ever run with. Nothing from outside the table reaches it."""
    p = PRODUCERS[producer]
    return [sys.executable, str(Path(tree) / p["entry"])] + [a.replace("{tree}", str(tree)) for a in p["args"]]


def load_lock(app=None):
    lock = json.loads(((app or APP) / "producers.lock.json").read_text())
    if not re.fullmatch(r"[0-9a-f]{40}", lock.get("commit", "")) or set(lock["families"]) != set(PRODUCERS):
        raise SystemExit("LOCK_INVALID")
    for path in lock["files"]:
        if path.startswith("/") or ".." in Path(path).parts: raise SystemExit("LOCK_INVALID path " + path)
    return lock


def stage(lock, producer, app, tree):
    """Copy this producer's pinned files into the scratch tree, refusing any file that differs from the lock."""
    staged = {}
    for path in lock["families"][producer]["files"]:
        digest = file_sha(app / "src" / path)
        if digest != lock["files"][path]: raise SystemExit("SOURCE_DIGEST_MISMATCH " + path)
        (tree / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(app / "src" / path, tree / path)
        staged[path] = digest
    return staged


def receipt_for(body):
    return {**body, "receipt_sha256": sha(canon(body))}


def verify_chain(chain, runs):
    """Every receipt hashes to itself and names the one before it, and the newest run file is unchanged.

    Returns the newest receipt hash (None for an empty chain). Anything else stops the run."""
    if not chain.exists(): return None
    prev = last = None
    for n, line in enumerate(chain.read_text().splitlines(), 1):
        if not line.strip(): continue
        try:
            r = json.loads(line); body = {k: v for k, v in r.items() if k != "receipt_sha256"}
            ok = sha(canon(body)) == r["receipt_sha256"] and r["predecessor_sha256"] == prev and RUN_ID.fullmatch(r["run_id"])
        except (ValueError, KeyError, TypeError):
            ok = False
        if not ok: raise SystemExit(f"PREDECESSOR_RECEIPT_INVALID line {n}")
        prev, last = r["receipt_sha256"], r
    if last is not None:
        run_file = runs / last["run_id"] / "run.json"
        if not run_file.is_file() or file_sha(run_file) != last["run_file_sha256"]:
            raise SystemExit("PREDECESSOR_RUN_FILE_CHANGED " + last["run_id"])
    return prev


def holds(url=HOLDS_URL, timeout=15):
    held, source, policy = set(STATIC_HELD), "static list (policy_as_of 2026-11-22)", "2026-11-22"
    if url:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "gspc-facts-candidate/0.1", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as f: q = json.load(f)["daily_report_quotation"]
            held |= set(q["held_axes"]); source, policy = f"live {url} unioned with the static list", q.get("policy_as_of")
        except Exception as e:  # the static list still holds; the run record says the live read failed
            source = f"static list only; live read failed ({type(e).__name__})"
    return held, source, policy


def axes_of(rel, producer):
    m = PER_AXIS.search(rel)
    return {m.group(1)} if m else set(PRODUCERS[producer]["axes"])


def collect(tree, staged, producer, held, dest):
    """Copy what the producer wrote to dest, write-once. Outputs of held or foreign axes are not kept."""
    kept, withheld, stored = [], [], {}
    for p in sorted(tree.rglob("*")):
        rel = p.relative_to(tree).as_posix()
        if p.is_symlink() or not p.is_file() or rel in staged or "__pycache__" in rel.split("/"): continue
        axes = axes_of(rel, producer)
        if axes & held or not axes <= set(PRODUCERS[producer]["axes"]):
            withheld.append({"path": rel, "axes": sorted(axes), "why": "held axis" if axes & held else "axis outside this producer"})
            continue
        data = p.read_bytes(); digest = sha(data); out = dest / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(stored[digest], out)
        except (KeyError, OSError):
            with out.open("xb") as f: f.write(data)
            out.chmod(0o444); stored.setdefault(digest, out)
        kept.append({"path": rel, "sha256": digest, "bytes": len(data)})
    return kept, withheld


def summarise(producer, dest, kept):
    """Counts and states per axis, read back from the stored outputs."""
    out = {}
    try:
        for k in kept:
            if producer == "financial" and k["path"].startswith("public/interop/") and PER_AXIS.search(k["path"]):
                d = json.loads((dest / k["path"]).read_text()); reg = d.get("regulatory_at_measurement") or {}
                out[d["axis"]] = {"status": d.get("status"), "n": d.get("n"), "n_attempted": d.get("n_attempted"),
                                  "tally": d.get("tally"), "as_of": d.get("as_of"), "content_id": d.get("content_id"),
                                  "regulatory_state": reg.get("state"),
                                  "source_acquisition": (reg.get("source_acquisition") or {}).get("mode")}
            if producer == "effect-binding" and k["path"].endswith("listed-probe-run.json"):
                rows = json.loads((dest / k["path"]).read_text())["rows"]
                binding = Counter(r.get("effect_binding_status") for r in rows)
                out["effect-binding"] = {"status": next(iter(binding)) if len(binding) == 1 else "MIXED", "n": len(rows),
                                         "probe_states": dict(Counter(r.get("state") for r in rows))}
    except (OSError, ValueError, KeyError, TypeError) as e:
        out["_summary_error"] = type(e).__name__
    return out


def write_once(path, data):
    with path.open("xb") as f: f.write(data)
    path.chmod(0o444)


def run(producer):
    lock = load_lock()
    runs = DATA / "runs"; runs.mkdir(parents=True, exist_ok=True)
    chain = runs / "receipts.jsonl"
    verify_chain(chain, runs)  # fail fast; checked again under the lock before appending
    held, hold_source, policy = holds()
    run_id = new_run_id(producer)
    work = WORK / run_id; tree = work / "tree"; tree.mkdir(parents=True)
    staged = stage(lock, producer, APP, tree)
    run_dir = runs / run_id; run_dir.mkdir()  # never reuse a run directory
    axes, cmd = set(PRODUCERS[producer]["axes"]), plan(producer, tree)
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(work / "home"), "XDG_CACHE_HOME": str(work / "cache"),
           "LANG": os.environ.get("LANG", "C.UTF-8"), "LC_ALL": os.environ.get("LC_ALL", "C.UTF-8"), "TZ": "UTC",
           "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "UTF-8"}
    started, t0, rc, out, err = now(), time.monotonic(), None, b"", b""
    if axes <= held:
        state = "HELD_NOT_RUN"
    else:
        try:
            p = subprocess.run(cmd, cwd=tree, env=env, capture_output=True, timeout=PRODUCERS[producer]["timeout_s"])
            rc, out, err = p.returncode, p.stdout, p.stderr
            state = "COMPLETED" if rc == 0 else "PRODUCER_FAILED"
        except subprocess.TimeoutExpired as e:
            out, err, state = e.stdout or b"", e.stderr or b"", "PRODUCER_TIMEOUT"
    ended, duration = now(), round(time.monotonic() - t0, 3)
    inputs_unchanged = all(file_sha(tree / p) == d for p, d in staged.items())
    kept, withheld = collect(tree, staged, producer, held, run_dir / "outputs")
    if state == "COMPLETED" and not kept: state = "NO_OUTPUT"
    write_once(run_dir / "producer.stdout.txt", out); write_once(run_dir / "producer.stderr.txt", err)
    summary = summarise(producer, run_dir / "outputs", kept)
    source = {"repo": lock["repo"], "commit": lock["commit"], "files_sha256": staged}
    record = {
        "schema": "csoai.gspc-facts-candidate-run/0.1", "run_id": run_id, "producer": producer, "axes": sorted(axes),
        "state": state, "exit_code": rc, "started_at": started, "ended_at": ended, "duration_s": duration,
        "command": [Path(cmd[0]).name] + [c.replace(str(tree), "<tree>") for c in cmd[1:]],
        "source": {**source, "inputs_unchanged_after_run": inputs_unchanged,
                   "not_vendored": sorted(lock.get("not_vendored", {}))},
        "runner_sha256": file_sha(Path(__file__)), "lock_sha256": file_sha(APP / "producers.lock.json"),
        "image": os.environ.get("GSPC_IMAGE"), "python": sys.version.split()[0], "pod": os.environ.get("HOSTNAME"),
        "holds": {"source": hold_source, "policy_as_of": policy, "held_axes": sorted(held), "withheld_outputs": withheld},
        "outputs": kept, "outputs_sha256": sha(canon(kept)),
        "logs": {"stdout_sha256": sha(out), "stderr_sha256": sha(err),
                 "stdout_tail": out[-4000:].decode("utf-8", "replace"), "stderr_tail": err[-4000:].decode("utf-8", "replace")},
        "summary": summary,
        "signature": "NOT_ISSUED", "publication": "NOT_PUBLISHED", "production_release_authority": False,
        "human_approval": "NOT_OBTAINED", "scope": SCOPE}
    encoded = (json.dumps(record, indent=1, ensure_ascii=False) + "\n").encode()
    write_once(run_dir / "run.json", encoded)
    with open(runs / ".receipts.lock", "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        prev = verify_chain(chain, runs)
        receipt = receipt_for({
            "schema": "csoai.gspc-facts-candidate-receipt/0.1", "run_id": run_id, "producer": producer, "state": state,
            "at": ended, "predecessor_sha256": prev, "run_file_sha256": sha(encoded),
            "outputs": len(kept), "withheld": len(withheld), "outputs_sha256": record["outputs_sha256"], "source": source,
            "axes": {a: {"status": s.get("status"), "n": s.get("n")} for a, s in summary.items() if isinstance(s, dict)},
            "signature": "NOT_ISSUED", "publication": "NOT_PUBLISHED", "scope": SCOPE})
        with chain.open("a") as f: f.write(json.dumps(receipt, sort_keys=True, separators=(",", ":")) + "\n")
    shutil.rmtree(work, ignore_errors=True)
    print(json.dumps({"run": run_id, "state": state, "exit_code": rc, "outputs": len(kept), "withheld": len(withheld),
                      "axes": receipt["axes"], "receipt_sha256": receipt["receipt_sha256"], "predecessor_sha256": prev}))
    return 0 if state in ("COMPLETED", "HELD_NOT_RUN") else 1


def verify(runs=None):
    """Read-only: the chain links, and every run file and output still hashes to what was recorded."""
    runs = runs or DATA / "runs"; chain = runs / "receipts.jsonl"
    tail = verify_chain(chain, runs)
    states, problems, n_out = Counter(), [], 0
    for line in (chain.read_text().splitlines() if chain.exists() else []):
        if not line.strip(): continue
        r = json.loads(line); d = runs / r["run_id"]
        try:
            raw = (d / "run.json").read_bytes()
            if sha(raw) != r["run_file_sha256"]: problems.append(r["run_id"] + ": run.json changed")
            for o in json.loads(raw)["outputs"]:
                n_out += 1
                if file_sha(d / "outputs" / o["path"]) != o["sha256"]: problems.append(f"{r['run_id']}: {o['path']} changed")
        except OSError as e:
            problems.append(f"{r['run_id']}: {type(e).__name__}")
        states[f"{r['producer']}:{r['state']}"] += 1
    print(json.dumps({"receipts": sum(states.values()), "tail_sha256": tail, "states": dict(states),
                      "outputs_checked": n_out, "problems": problems}))
    return 1 if problems else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Run one pinned GSPC fact producer as an unsigned candidate, or verify the volume.")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--producer", choices=sorted(PRODUCERS))
    g.add_argument("--verify", action="store_true")
    a = ap.parse_args(argv)
    return verify() if a.verify else run(a.producer)


if __name__ == "__main__":
    sys.exit(main())
