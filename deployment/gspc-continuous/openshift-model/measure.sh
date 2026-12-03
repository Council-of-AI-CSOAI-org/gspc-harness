#!/bin/bash
# Start llama.cpp inside this pod, run the frozen bank once, stop the server. No network listener leaves the pod.
set -uo pipefail
M="/data/models/${GSPC_MODEL_FILE}"
if [ ! -s "$M" ]; then echo '{"status":"MODEL_MISSING"}'; exit 2; fi
export GSPC_SERVER_VERSION="$(llama-server --version 2>&1 | head -1)"
llama-server --model "$M" --alias qwen2.5-0.5b-instruct-fp16 --host 127.0.0.1 --port 8080 \
  --ctx-size 2048 --threads 2 --seed 0 > /tmp/server.log 2>&1 &
SERVER=$!
ready=0
for _ in $(seq 1 90); do
  if python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2)" 2>/dev/null; then ready=1; break; fi
  sleep 2
done
if [ "$ready" != 1 ]; then echo '{"status":"SERVER_NOT_READY"}'; tail -5 /tmp/server.log; kill "$SERVER" 2>/dev/null; exit 3; fi
python3 /app/run_openshift.py
rc=$?
kill "$SERVER" 2>/dev/null; wait "$SERVER" 2>/dev/null
exit $rc
