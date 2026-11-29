#!/usr/bin/env bash
# Validate WSL mirrored networking from the Windows host. This script is driven
# by tools/connect/windows/validate-mirrored.ps1, which writes the temporary
# .wslconfig and restores it in a finally block. Run inside kaos-build only.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORKSPACE="$(cd "$SCRIPT_DIR/../.." && pwd)"
EVIDENCE_DIR="${EVIDENCE_DIR:-/mnt/c/Users/321/AppData/Local/Temp/opencode/mirrored-evidence}"
WSL_CONFIG="${WSL_CONFIG:-/mnt/c/Users/321/.wslconfig}"
HOST_PORT="${HOST_PORT:-17620}"
HOST_PROJECT_WIN='C:\Users\321\Desktop\KAOS-OS'
HOST_PROJECT_POSIX='/mnt/c/Users/321/Desktop/KAOS-OS'
API_URL='http://127.0.0.1:7610'

mkdir -p "$EVIDENCE_DIR"
exec > >(tee "$EVIDENCE_DIR/validate.log") 2>&1

FIREWALL_RULE_APPLIED=0

cleanup() {
    status=$?
    if [[ "$FIREWALL_RULE_APPLIED" -eq 1 ]]; then
        ps_script firewall-rule.ps1 -Action remove -Port "$HOST_PORT" >/dev/null 2>&1 || true
    fi
    ps_script stop-host-server.ps1 \
        -PidFile "$(wslpath -w "$EVIDENCE_DIR/host-server.pid")" >/dev/null 2>&1 || true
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

ps_script() {
    local name="${1%.ps1}"
    shift
    powershell.exe -NoProfile -ExecutionPolicy Bypass \
        -File "$(wslpath -w "$SCRIPT_DIR/windows/$name.ps1")" "$@"
}

echo '[1/6] Preflight: mirrored config and WSL environment'
grep -qi microsoft /proc/version || fail 'this script must run inside WSL'
[[ -f "$WSL_CONFIG" ]] || fail "missing temporary WSL config: $WSL_CONFIG"
grep -Eq 'networkingMode[[:space:]]*=[[:space:]]*mirrored' "$WSL_CONFIG" || \
    fail 'networkingMode=mirrored is not configured'
grep -Eq 'firewall[[:space:]]*=[[:space:]]*true' "$WSL_CONFIG" || \
    fail 'firewall=true is not configured'
echo "MIRRORED_CONFIG_OK $(grep -E 'networkingMode|firewall' "$WSL_CONFIG" | tr '\n' ' ')"

echo '[2/6] Explicit firewall rule attempt'
if ps_script firewall-rule.ps1 -Action add -Port "$HOST_PORT"; then
    FIREWALL_RULE_APPLIED=1
else
    echo "FIREWALL_RULE_NOT_APPLIED reason=requires-elevation; continuing with wslconfig firewall=true"
fi

echo '[3/6] Start the loopback Platform API'
export PYTHONPATH="$WORKSPACE${PYTHONPATH:+:$PYTHONPATH}"
python3 -m kaos.platform_api.server > "$EVIDENCE_DIR/platform-api.log" 2>&1 &
API_PID=$!
ready=0
for _ in $(seq 1 30); do
    if curl -fsS "$API_URL/v0/capabilities" > "$EVIDENCE_DIR/capabilities-local.json" 2>/dev/null; then
        ready=1
        break
    fi
    sleep 1
done
if [[ "$ready" -ne 1 ]]; then
    tail -n 80 "$EVIDENCE_DIR/platform-api.log" >&2
    fail 'Platform API did not become ready'
fi
python3 - "$EVIDENCE_DIR/capabilities-local.json" <<'PY'
import json
import sys
from pathlib import Path

capabilities = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
if capabilities['adapter']['kind'] != 'wsl':
    raise SystemExit(f"unexpected adapter: {capabilities['adapter']['kind']}")
if 'paths' not in capabilities['domains']:
    raise SystemExit('paths domain missing from capabilities')
print('CAPABILITIES_FIRST_OK adapter=wsl paths=declared')
PY

echo '[4/6] WSL reaches a Windows host listener over mirrored networking'
HOST_IP="$(ps_script host-ip.ps1 | tail -n 1 | tr -d '\r')"
[[ -n "$HOST_IP" ]] || fail 'could not determine host IPv4 address'
ps_script start-host-server.ps1 \
    -Port "$HOST_PORT" \
    -Directory "$(wslpath -w "$EVIDENCE_DIR")" \
    -PidFile "$(wslpath -w "$EVIDENCE_DIR/host-server.pid")"
MIRROR_ENDPOINT=''
for endpoint in "$HOST_IP" '127.0.0.1' 'localhost'; do
    if curl -fsS --max-time 10 \
        "http://$endpoint:$HOST_PORT/kaos-mirror-probe.txt" \
        > "$EVIDENCE_DIR/host-probe.txt" 2>/dev/null; then
        if grep -q 'KAOS_MIRROR_HOST_OK' "$EVIDENCE_DIR/host-probe.txt"; then
            MIRROR_ENDPOINT="$endpoint"
            break
        fi
    fi
done
[[ -n "$MIRROR_ENDPOINT" ]] || \
    fail "WSL could not reach the host listener at $HOST_IP, 127.0.0.1 or localhost on port $HOST_PORT"
echo "WSL_TO_HOST_MIRRORED_OK endpoint=$MIRROR_ENDPOINT host=$HOST_IP port=$HOST_PORT"

echo '[5/6] Windows host reaches the WSL loopback API in mirrored mode'
ps_script check-api.ps1 -WindowsPath "$HOST_PROJECT_WIN" \
    -ExpectedPosixPath "$HOST_PROJECT_POSIX" \
    > "$EVIDENCE_DIR/host-api.txt"
cat "$EVIDENCE_DIR/host-api.txt"
grep -q 'mode=mirrored' "$EVIDENCE_DIR/host-api.txt" || \
    fail 'host API check did not report mirrored mode'
echo 'HOST_TO_WSL_MIRRORED_OK capabilities-first path translation passed'

echo '[6/6] Record result'
if [[ "$FIREWALL_RULE_APPLIED" -eq 1 ]]; then
    echo 'FIREWALL_RULE_OK explicit inbound probe rule applied and will be removed'
else
    echo 'FIREWALL_RULE_PARTIAL wslconfig firewall=true active; explicit rule requires elevation'
fi
echo 'PASS: mirrored networking validated in both directions'
