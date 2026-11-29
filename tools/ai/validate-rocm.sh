#!/usr/bin/env bash
# Validate the pinned ROCm/HIP inference path against the signed Tier A model.
# Source-only: it downloads and builds llama.cpp at the KAOS pin when needed.
set -euo pipefail

WORKSPACE="${KAOS_WORKSPACE:-$(cd "$(dirname "$0")/../.." && pwd)}"
PREFIX="${1:-/opt/kaos/llama-hip-10.2}"
MODEL_ID="${KAOS_MODEL_ID:-qwen2.5-0.5b-instruct-q4-k-m}"
EVIDENCE="${KAOS_EVIDENCE_DIR:-/tmp/kaos-rocm-evidence}"
PIN="b80ec40d090c71399d9eb42eed17f4575ddef97c"

export PYTHONPATH="$WORKSPACE${PYTHONPATH:+:$PYTHONPATH}"
export PATH=/opt/rocm/bin:$PATH
export LD_LIBRARY_PATH=/opt/rocm/lib:${LD_LIBRARY_PATH:-}
export HSA_ENABLE_DXG_DETECTION=1
export KAOS_LLAMA_SERVER="$PREFIX/bin/llama-server"
export KAOS_MODEL_DIR="${KAOS_MODEL_DIR:-/opt/kaos/models}"
export KAOS_MODEL_REGISTRY="${KAOS_MODEL_REGISTRY:-$KAOS_MODEL_DIR/registry.json}"

mkdir -p "$EVIDENCE"
cd "$WORKSPACE"

cleanup() {
    pkill -TERM -f 'python3 -m kaos ai serve' 2>/dev/null || true
    pkill -TERM -f 'python3 -m kaos.platform_api.server' 2>/dev/null || true
    pkill -TERM -f "$PREFIX/bin/llama-server" 2>/dev/null || true
}
trap cleanup EXIT
cleanup
sleep 1

echo '[1/4] ROCm toolchain'
cat /opt/rocm/core-*/.info/version 2>/dev/null || cat /opt/rocm/.info/version 2>/dev/null || true
rocminfo 2>/dev/null | grep -E 'Name:|Marketing Name:' | head -8 || true

echo '[2/4] Pinned llama.cpp HIP runtime'
if [[ ! -x "$KAOS_LLAMA_SERVER" ]]; then
    GPU_TARGETS=gfx1200 ./tools/ai/build-llama.sh "$PREFIX" hip
fi
actual="$(git -C "$PREFIX/src/llama.cpp" rev-parse HEAD)"
if [[ "$actual" != "$PIN" ]]; then
    echo "Unexpected llama.cpp commit: $actual (expected $PIN)" >&2
    exit 1
fi
echo "Pinned commit: $actual"

echo '[3/4] Platform API and KAOS AI endpoint'
python3 -m kaos.platform_api.server > "$EVIDENCE/platform-api.log" 2>&1 &
for _ in $(seq 1 30); do
    if curl -fsS http://127.0.0.1:7610/v0/gpu > "$EVIDENCE/gpu.json" 2>/dev/null; then
        break
    fi
    sleep 1
done
test -s "$EVIDENCE/gpu.json"

python3 -m kaos ai serve --id "$MODEL_ID" --device auto --ctx 2048 \
    --port 7612 --runtime-port 7613 > "$EVIDENCE/serve.log" 2>&1 &
ready=0
for _ in $(seq 1 120); do
    if curl -fsS http://127.0.0.1:7612/v1/health > "$EVIDENCE/health.json" 2>/dev/null; then
        ready=1
        break
    fi
    sleep 1
done
if [[ "$ready" -ne 1 ]]; then
    echo 'KAOS AI endpoint did not become ready' >&2
    tail -n 100 "$EVIDENCE/serve.log" >&2
    exit 1
fi

echo '[4/4] Real completion'
cat > "$EVIDENCE/chat.json" <<JSON
{"model":"$MODEL_ID","messages":[{"role":"user","content":"Reply with exactly: GPU OK"}],"temperature":0,"max_tokens":32}
JSON
curl -fsS -H 'Content-Type: application/json' --data @"$EVIDENCE/chat.json" \
    http://127.0.0.1:7612/v1/chat/completions > "$EVIDENCE/chat-result.json"
python3 - "$EVIDENCE" <<'PY'
import json
import sys
from pathlib import Path

root = Path(sys.argv[1])
gpu = json.loads((root / "gpu.json").read_text())
result = json.loads((root / "chat-result.json").read_text())
choice = result["choices"][0]
print("backend:", gpu.get("backend"))
print("rocm:", gpu.get("driver_versions", {}).get("rocm"))
print("architecture:", gpu.get("devices", [{}])[0].get("architecture"))
print("content:", repr(choice["message"]["content"]))
print("finish_reason:", choice["finish_reason"])
if "GPU OK" not in choice["message"]["content"]:
    raise SystemExit("expected GPU OK in completion")
PY
echo "PASS: pinned ROCm HIP inference; evidence in $EVIDENCE"
