#!/usr/bin/env bash
# Validate the app-level WSL Desktop profile contract from ADR-0001.
# Run inside kaos-build with this repository mounted.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORKSPACE="$(cd "$SCRIPT_DIR/../.." && pwd)"
EVIDENCE_DIR="${EVIDENCE_DIR:-/mnt/c/Users/321/AppData/Local/Temp/opencode/desktop-profile-evidence}"

mkdir -p "$EVIDENCE_DIR"
exec > >(tee "$EVIDENCE_DIR/validate.log") 2>&1

fail() {
    echo "FAIL: $*" >&2
    exit 1
}

export PYTHONPATH="$WORKSPACE${PYTHONPATH:+:$PYTHONPATH}"

echo '[1/3] Desktop app catalog'
python3 -m kaos desktop apps > "$EVIDENCE_DIR/apps.txt"
cat "$EVIDENCE_DIR/apps.txt"
grep -q '^kaos-settings .*wslg' "$EVIDENCE_DIR/apps.txt" || \
    fail 'kaos-settings is not marked WSLg-supported'
grep -q '^kaos-session .*native-only' "$EVIDENCE_DIR/apps.txt" || \
    fail 'kaos-session is not marked native-only'

echo '[2/3] WSLg session probe'
python3 -m kaos desktop probe --adapter wsl > "$EVIDENCE_DIR/probe.json"
cat "$EVIDENCE_DIR/probe.json"
python3 - "$EVIDENCE_DIR/probe.json" <<'PY'
import json
import sys
from pathlib import Path

probe = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
if probe['adapter_kind'] != 'wsl' or probe['desktop_session'] != 'wslg-app':
    raise SystemExit(f'unexpected WSL desktop probe: {probe}')
print('WSLG_PROBE_OK desktop_session=wslg-app')
PY

echo '[3/3] Full shell remains native-only'
if python3 -m kaos desktop launch --id kaos-session --adapter wsl --execute \
    > "$EVIDENCE_DIR/launch.txt" 2>&1; then
    fail 'full shell launch was not rejected on WSL'
fi
cat "$EVIDENCE_DIR/launch.txt"
grep -q 'requires a full desktop session' "$EVIDENCE_DIR/launch.txt" || \
    fail 'missing actionable ADR-0001 rejection message'

echo 'PASS: WSL Desktop app-level integration validated; full shell correctly native-only'
