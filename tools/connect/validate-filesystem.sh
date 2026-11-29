#!/usr/bin/env bash
# Validate ADR-0005 shared-directory ownership and the WSL NAT path from a
# real Windows host. Run this inside the disposable kaos-build distro:
#
#   bash /mnt/c/Users/321/Desktop/KAOS-OS/tools/connect/validate-filesystem.sh
#
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORKSPACE="$(cd "$SCRIPT_DIR/../.." && pwd)"
EVIDENCE_DIR="${EVIDENCE_DIR:-/mnt/c/Users/321/AppData/Local/Temp/opencode/filesystem-evidence}"
STRESS_ROOT="${STRESS_ROOT:-/mnt/c/Users/321/AppData/Local/Temp/opencode/kaos-fs-stress}"
LINUX_ROOT="${LINUX_ROOT:-/tmp/kaos-fs-stress}"
CONFIG_DIR="${CONFIG_DIR:-/tmp/kaos-fs-stress-config}"
WSL_DISTRO="${WSL_DISTRO:-kaos-build}"
HOST_PROJECT_WIN='C:\Users\321\Desktop\KAOS-OS'
HOST_PROJECT_POSIX='/mnt/c/Users/321/Desktop/KAOS-OS'

WIN_SHARED="$STRESS_ROOT/managed-windows"
LINUX_SHARED="$LINUX_ROOT/managed-linux"

mkdir -p "$EVIDENCE_DIR"
exec > >(tee "$EVIDENCE_DIR/validate.log") 2>&1

cleanup() {
    status=$?
    if [[ -n "${API_PID:-}" ]]; then
        kill "$API_PID" 2>/dev/null || true
        wait "$API_PID" 2>/dev/null || true
    fi
    ps_script release-lock.ps1 -Directory "$(win_path "$WIN_SHARED")" >/dev/null 2>&1 || true
    exit "$status"
}
trap cleanup EXIT

fail() {
    echo "FAIL: $*" >&2
    exit 1
}

expect_failure() {
    if "$@"; then
        fail "expected command to be rejected: $*"
    fi
}

win_path() {
    wslpath -w "$1"
}

ps_script() {
    local name="${1%.ps1}"
    shift
    powershell.exe -NoProfile -ExecutionPolicy Bypass \
        -File "$(win_path "$SCRIPT_DIR/windows/$name.ps1")" "$@"
}

kaos() {
    PYTHONPATH="$WORKSPACE${PYTHONPATH:+:$PYTHONPATH}" \
    KAOS_CONFIG_DIR="$CONFIG_DIR" \
        python3 -m kaos "$@"
}

echo "[0/7] Preflight"
command -v wslpath >/dev/null || fail "wslpath is required"
command -v powershell.exe >/dev/null || fail "powershell.exe is required from WSL"
command -v curl >/dev/null || fail "curl is required"
grep -qi microsoft /proc/version || fail "this script must run inside WSL"
root_fs="$(findmnt -no FSTYPE /)"
drvfs="$(findmnt -no FSTYPE /mnt/c)"
case "$root_fs" in
    ext4) ;;
    *) fail "expected ext4 rootfs, got $root_fs" ;;
esac
case "$drvfs" in
    9p|drvfs) ;;
    *) fail "expected drvfs mount at /mnt/c, got $drvfs" ;;
esac
echo "rootfs=$root_fs /mnt/c=$drvfs"

rm -rf "$LINUX_ROOT" "$CONFIG_DIR" "$STRESS_ROOT"
mkdir -p "$LINUX_ROOT" "$CONFIG_DIR" "$STRESS_ROOT"

echo "[1/7] Create managed directories with explicit owners"
kaos connect dirs create "$LINUX_SHARED" --owner linux
kaos connect dirs create "$WIN_SHARED" --owner windows --case-insensitive
python3 - "$LINUX_SHARED/.kaos-shared.json" "$WIN_SHARED/.kaos-shared.json" <<'PY'
import json
import sys
from pathlib import Path

linux = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
windows = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
assert linux["owner"] == "linux" and linux["case_sensitive"] is True, linux
assert windows["owner"] == "windows" and windows["case_sensitive"] is False, windows
print("MANIFESTS_OK linux/linux-case-sensitive windows/windows-case-insensitive")
PY

echo "[2/7] Advisory lock: owner-only acquisition and release"
kaos connect dirs check "$LINUX_SHARED" --actor linux
expect_failure kaos connect dirs check "$LINUX_SHARED" --actor linux
kaos connect dirs release "$LINUX_SHARED" --actor linux
kaos connect dirs check "$LINUX_SHARED" --actor linux
kaos connect dirs release "$LINUX_SHARED" --actor linux
echo "LINUX_LOCK_OK"

echo "[3/7] Advisory lock: other side blocked until Windows releases"
expect_failure kaos connect dirs check "$WIN_SHARED" --actor linux
ps_script acquire-lock.ps1 -Directory "$(win_path "$WIN_SHARED")"
expect_failure kaos connect dirs check "$WIN_SHARED" --actor windows
ps_script release-lock.ps1 -Directory "$(win_path "$WIN_SHARED")"
kaos connect dirs check "$WIN_SHARED" --actor windows
kaos connect dirs release "$WIN_SHARED" --actor windows
echo "CROSS_OS_LOCK_OK"

echo "[4/7] Mixed Windows/Linux writes on /mnt/c"
ps_script write-file.ps1 \
    -Path "$(win_path "$WIN_SHARED/from-windows.txt")" \
    -Text "windows-to-linux payload 42"
python3 - "$WIN_SHARED/from-windows.txt" <<'PY'
import sys
from pathlib import Path

text = Path(sys.argv[1]).read_text(encoding="utf-8")
if text != "windows-to-linux payload 42":
    raise SystemExit(f"unexpected Windows-written content: {text!r}")
print("WINDOWS_TO_LINUX_OK")
PY
python3 - "$WIN_SHARED/from-linux.txt" <<'PY'
import sys
from pathlib import Path

Path(sys.argv[1]).write_text("linux-to-windows payload 7", encoding="utf-8")
print("LINUX_WRITE_OK")
PY
ps_script read-file.ps1 \
    -Path "$(win_path "$WIN_SHARED/from-linux.txt")" \
    -Expected "linux-to-windows payload 7"

echo "[5/7] Case behaviour on both filesystems"
ps_script write-file.ps1 \
    -Path "$(win_path "$WIN_SHARED/MixedCase.TXT")" \
    -Text "case-probe"
if [[ ! -f "$WIN_SHARED/mixedcase.txt" ]]; then
    fail "drvfs did not expose MixedCase.TXT as mixedcase.txt"
fi
echo "DRVFS_CASE_INSENSITIVE_OK"
python3 - "$LINUX_SHARED" <<'PY'
import sys
from pathlib import Path

root = Path(sys.argv[1])
(root / "Case.txt").write_text("upper", encoding="utf-8")
(root / "case.txt").write_text("lower", encoding="utf-8")
if (root / "Case.txt").read_text(encoding="utf-8") != "upper":
    raise SystemExit("ext4 lost Case.txt")
if (root / "case.txt").read_text(encoding="utf-8") != "lower":
    raise SystemExit("ext4 lost case.txt")
print("EXT4_CASE_SENSITIVE_OK")
PY
ps_script check-wsl-unc.ps1 \
    -UncPath "\\\\wsl\$\\$WSL_DISTRO\\tmp\\kaos-fs-stress\\managed-linux\\Case.txt"

echo "[6/7] Platform API loopback and path translation"
export PYTHONPATH="$WORKSPACE${PYTHONPATH:+:$PYTHONPATH}"
python3 -m kaos.platform_api.server > "$EVIDENCE_DIR/platform-api.log" 2>&1 &
API_PID=$!
ready=0
for _ in $(seq 1 30); do
    if curl -fsS http://127.0.0.1:7610/v0/capabilities > "$EVIDENCE_DIR/capabilities.json" 2>/dev/null; then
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
if "paths" not in capabilities["domains"]:
    raise SystemExit("paths domain missing from capabilities")
print("CAPABILITIES_FIRST_OK adapter=wsl paths=declared")
PY

cat > "$EVIDENCE_DIR/path-win32.json" <<'JSON'
{"path":"C:\\Users\\321\\Desktop\\KAOS-OS","direction":"win32->posix"}
JSON
curl -fsS -H 'Content-Type: application/json' \
    --data @"$EVIDENCE_DIR/path-win32.json" \
    http://127.0.0.1:7610/v0/paths/translate > "$EVIDENCE_DIR/path-win32-result.json"
python3 - "$EVIDENCE_DIR/path-win32-result.json" "$HOST_PROJECT_POSIX" <<'PY'
import json
import sys
from pathlib import Path

result = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
if result["path"] != sys.argv[2]:
    raise SystemExit(f"unexpected translation: {result!r}")
print("WSL_PATH_TRANSLATION_OK")
PY

cat > "$EVIDENCE_DIR/path-posix.json" <<'JSON'
{"path":"/mnt/c/Users/321/Desktop/KAOS-OS","direction":"posix->win32"}
JSON
curl -fsS -H 'Content-Type: application/json' \
    --data @"$EVIDENCE_DIR/path-posix.json" \
    http://127.0.0.1:7610/v0/paths/translate > "$EVIDENCE_DIR/path-posix-result.json"
python3 - "$EVIDENCE_DIR/path-posix-result.json" "$HOST_PROJECT_WIN" <<'PY'
import json
import sys
from pathlib import Path

result = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
if result["path"] != sys.argv[2]:
    raise SystemExit(f"unexpected translation: {result!r}")
print("POSIX_PATH_TRANSLATION_OK")
PY

echo "[7/7] Windows host reaches the WSL loopback API over NAT"
ps_script check-api.ps1 -WindowsPath "$HOST_PROJECT_WIN" \
    -ExpectedPosixPath "$HOST_PROJECT_POSIX"

echo "PASS: ext4 and /mnt/c mixed I/O, managed one-owner locks, and NAT loopback validated"
