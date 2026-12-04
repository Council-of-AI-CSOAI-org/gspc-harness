"""Fetch the pinned GGUF once into the model volume; refuse it unless its SHA-256 matches the pin."""
import hashlib, json, os, urllib.request
from pathlib import Path

name, rev, want = os.environ["GSPC_MODEL_FILE"], os.environ["GSPC_MODEL_REVISION"], os.environ["GSPC_MODEL_SHA256"]
models = Path("/data/models"); models.mkdir(parents=True, exist_ok=True)
(Path("/data/runs")).mkdir(parents=True, exist_ok=True)
dest, part = models / name, models / (name + ".part")


def digest(p):
    with p.open("rb") as f: return hashlib.file_digest(f, "sha256").hexdigest()


if dest.exists() and digest(dest) == want:
    print(json.dumps({"status": "PRESENT_VERIFIED", "sha256": want})); raise SystemExit(0)
url = f"https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/{rev}/{name}"
h = hashlib.sha256()
with urllib.request.urlopen(url, timeout=60) as r, part.open("wb") as f:
    while chunk := r.read(1 << 20):
        h.update(chunk); f.write(chunk)
got = h.hexdigest()
if got != want:
    part.unlink(missing_ok=True)
    print(json.dumps({"status": "DIGEST_MISMATCH", "got": got, "want": want})); raise SystemExit(3)
part.replace(dest)
print(json.dumps({"status": "FETCHED_VERIFIED", "sha256": got, "bytes": dest.stat().st_size, "revision": rev}))
