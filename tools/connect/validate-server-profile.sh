#!/usr/bin/env bash
# Exercise the WSL Server profile's declared service lifecycle without applying
# firewall or systemd changes. Run inside kaos-build with this repo mounted.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORKSPACE="$(cd "$SCRIPT_DIR/../.." && pwd)"
EVIDENCE_DIR="${EVIDENCE_DIR:-/mnt/c/Users/321/AppData/Local/Temp/opencode/server-profile-evidence}"
API_URL="http://127.0.0.1:7610"
LOOPBACK_PORT=17611
LAN_NOTE_PORT=17612

mkdir -p "$EVIDENCE_DIR"
exec > >(tee "$EVIDENCE_DIR/validate.log") 2>&1

SERVICE_ID=""
LAN_ID=""

cleanup() {
    status=$?
    if [[ -n "$LAN_ID" ]]; then
        curl -fsS -X DELETE "$API_URL/v0/services/$LAN_ID" >/dev/null 2>&1 || true
    fi
    if [[ -n "$SERVICE_ID" ]]; then
        curl -fsS -X DELETE "$API_URL/v0/services/$SERVICE_ID" >/dev/null 2>&1 || true
    fi
    if [[ -n "${API_PID:-}" ]]; then
        kill "$API_PID" 2>/dev/null || true
        wait "$API_PID" 2>/dev/null || true
    fi
    exit "$status"
}
trap cleanup EXIT

fail() {
    echo "FAIL: $*" >&2
    exit 1
}

kaos() {
    PYTHONPATH="$WORKSPACE${PYTHONPATH:+:$PYTHONPATH}" \
        python3 -m kaos --api-url "$API_URL" "$@"
}

echo "[1/5] Declarative WSL profiles"
kaos profile list --target wsl > "$EVIDENCE_DIR/profiles.txt"
grep -q '^wsl/server ' "$EVIDENCE_DIR/profiles.txt" || fail "wsl/server profile is missing"
grep -q '^wsl/developer ' "$EVIDENCE_DIR/profiles.txt" || fail "wsl/developer profile is missing"
python3 - "$WORKSPACE" <<'PY'
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
from kaos.profiles import get_profile

server = get_profile("wsl", "server")
developer = get_profile("wsl", "developer")
assert server is not None and server.desktop_session == "none", server
assert "services" in server.api_domains, server
assert developer is not None and "gpu-dev" in developer.package_groups, developer
print("PROFILES_OK server=headless developer=gpu-dev")
PY

echo "[2/5] Start the loopback Platform API"
export PYTHONPATH="$WORKSPACE${PYTHONPATH:+:$PYTHONPATH}"
python3 -m kaos.platform_api.server > "$EVIDENCE_DIR/platform-api.log" 2>&1 &
API_PID=$!
ready=0
for _ in $(seq 1 30); do
    if curl -fsS "$API_URL/v0/capabilities" > "$EVIDENCE_DIR/capabilities.json" 2>/dev/null; then
        ready=1
        break
    fi
    sleep 1
done
if [[ "$ready" -ne 1 ]]; then
    tail -n 80 "$EVIDENCE_DIR/platform-api.log" >&2
    fail "Platform API did not become ready"
fi
python3 - "$EVIDENCE_DIR/capabilities.json" <<'PY'
import json
import sys
from pathlib import Path

capabilities = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
if capabilities["adapter"]["kind"] != "wsl":
    raise SystemExit(f"unexpected adapter: {capabilities['adapter']['kind']}")
if "services" not in capabilities["domains"]:
    raise SystemExit("services domain missing from capabilities")
print("CAPABILITIES_FIRST_OK adapter=wsl services=declared")
PY

echo "[3/5] Loopback service expose, list, get and withdraw"
kaos service expose --name kaos-profile-test --port "$LOOPBACK_PORT" \
    --bind loopback --lifetime transient > "$EVIDENCE_DIR/expose-loopback.json"
SERVICE_ID="$(python3 - "$EVIDENCE_DIR/expose-loopback.json" <<'PY'
import json
import sys
from pathlib import Path

print(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["id"])
PY
)"
grep -q 'WSL localhost forwarding (NAT); no firewall change' \
    "$EVIDENCE_DIR/expose-loopback.json" || fail "loopback adapter note missing"
kaos service list > "$EVIDENCE_DIR/services-before.json"
curl -fsS "$API_URL/v0/services/$SERVICE_ID" > "$EVIDENCE_DIR/service-get.json"
python3 - "$EVIDENCE_DIR/services-before.json" "$EVIDENCE_DIR/service-get.json" "$SERVICE_ID" <<'PY'
import json
import sys
from pathlib import Path

before = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
service = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
service_id = sys.argv[3]
if service_id not in {item["id"] for item in before}:
    raise SystemExit("exposed service did not appear in the registry")
if service["id"] != service_id or service["bind"] != "loopback":
    raise SystemExit(f"unexpected service record: {service}")
if service["address"] != "127.0.0.1:17611":
    raise SystemExit(f"unexpected address: {service['address']}")
print("SERVICE_LIFECYCLE_OK exposed, listed and fetched")
PY
kaos service withdraw "$SERVICE_ID" > "$EVIDENCE_DIR/withdraw.txt"
if curl -fsS "$API_URL/v0/services/$SERVICE_ID" >/dev/null 2>&1; then
    fail "withdrawn service was still reachable"
fi
SERVICE_ID=""
echo "SERVICE_WITHDRAW_OK"

echo "[4/5] LAN exposure remains a documented note only"
kaos service expose --name kaos-profile-lan-note --port "$LAN_NOTE_PORT" \
    --bind lan --lifetime transient --confirm-lan > "$EVIDENCE_DIR/expose-lan.json"
LAN_ID="$(python3 - "$EVIDENCE_DIR/expose-lan.json" <<'PY'
import json
import sys
from pathlib import Path

print(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["id"])
PY
)"
grep -q 'mirrored networking + Hyper-V firewall rule (not applied in PoC)' \
    "$EVIDENCE_DIR/expose-lan.json" || fail "mirrored-networking note missing"
kaos service withdraw "$LAN_ID" > "$EVIDENCE_DIR/withdraw-lan.txt"
LAN_ID=""
echo "LAN_NOTE_OK no firewall or systemd change applied"

echo "[5/5] Developer toolchain probe"
python3 - "$WORKSPACE" <<'PY'
import shutil
import sys

sys.path.insert(0, sys.argv[1])
from kaos.profiles import get_profile

developer = get_profile("wsl", "developer")
assert developer is not None
for tool in ("python3", "gcc", "g++", "cmake", "git", "curl", "make"):
    if shutil.which(tool) is None:
        raise SystemExit(f"developer tool missing: {tool}")
print("DEVELOPER_TOOLCHAIN_OK python3 gcc g++ cmake git curl make")
PY
printf 'developer extras: ninja=%s pkg-config=%s containers=%s\n' \
    "$(command -v ninja || echo missing)" \
    "$(command -v pkg-config || echo missing)" \
    "$(command -v docker || echo missing)"

echo "PASS: WSL server service lifecycle and developer toolchain probe validated"
