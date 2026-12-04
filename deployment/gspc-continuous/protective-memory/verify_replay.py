"""Verify all three exact byte streams without relying on host utility availability."""
import hashlib,sys
from pathlib import Path
out=Path(sys.argv[1])
for name in ("report.json","otel.json","ocsf.json"):
    expected=(Path(__file__).resolve().parent/"evidence"/name).read_bytes()
    actual=(out/name).read_bytes()
    if expected!=actual:raise SystemExit("Byte mismatch: "+name)
    print(name,hashlib.sha256(actual).hexdigest(),"EXACT_BYTES_MATCH")
