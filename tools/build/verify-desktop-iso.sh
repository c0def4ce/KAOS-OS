#!/usr/bin/env bash
# Boot a desktop-test KAOS ISO under QEMU TCG and verify its X window capture.
# Usage: verify-desktop-iso.sh <image.iso> [work-dir]
set -euo pipefail

usage() {
    cat <<EOF
Usage: $(basename "$0") <image.iso> [work-dir]

Boots an ISO prepared by prepare-desktop-root.sh under QEMU TCG with a serial
console. The guest writes an XWD capture of the mapped KAOS Qt window to the
serial log; this script decodes it and asserts a nonblank 800x600 fullscreen
framebuffer.
It proves a visible Qt window, not a real session manager. Work files are kept
in work-dir (default: a new temporary directory). KAOS_BOOT_TIMEOUT defaults to
900 seconds because TCG boots and Qt startup are slow.
EOF
}

die() { echo "ERROR: $*" >&2; exit 1; }

ISO="${1:-}"
WORK="${2:-}"
[[ -n "$ISO" && -f "$ISO" ]] || { usage; die "ISO path is required"; }
command -v qemu-system-x86_64 >/dev/null 2>&1 || die "qemu-system-x86_64 is missing"
command -v python3 >/dev/null 2>&1 || die "python3 is missing"
TIMEOUT="${KAOS_BOOT_TIMEOUT:-900}"
[[ "$TIMEOUT" =~ ^[0-9]+$ ]] || die "KAOS_BOOT_TIMEOUT must be an integer"
if [[ -z "$WORK" ]]; then
    WORK="$(mktemp -d)"
    echo "WORK_DIR=$WORK"
fi
mkdir -p "$WORK"
LOG="$WORK/desktop-boot.log"
OUT="$WORK/kaos-window.xwd"
rm -f "$LOG" "$OUT"

echo "[1/3] Booting $ISO for up to ${TIMEOUT}s"
timeout -s TERM "${TIMEOUT}s" qemu-system-x86_64 \
    -machine pc,accel=tcg -m 2048 -smp 2 \
    -cdrom "$ISO" -boot d -display none -monitor none \
    -serial "file:$LOG" -no-reboot || true
[[ -s "$LOG" ]] || die "QEMU wrote no serial log"

echo '[2/3] Checking visible Qt session evidence'
grep -q 'Linux version' "$LOG" || { tail -20 "$LOG" >&2; die "kernel did not boot"; }
grep -q 'Active: active (running)' "$LOG" || { tail -20 "$LOG" >&2; die "shell service did not stay active"; }
grep -q 'Main PID: [0-9]\+ (kaos-session)' "$LOG" || { tail -20 "$LOG" >&2; die "kaos-session was not the service main process"; }
grep -q 'Xvfb :99 -screen 0 800x600x24' "$LOG" || { tail -20 "$LOG" >&2; die "Xvfb did not start"; }
grep -q 'QT_QPA_PLATFORM=xcb' "$LOG" || { tail -20 "$LOG" >&2; die "Qt xcb platform was not selected"; }
grep -q 'dimensions:    800x600 pixels' "$LOG" || { tail -20 "$LOG" >&2; die "X display was not available"; }
grep -qE 'KAOS_WINDOW_ID=0x[0-9a-f]+' "$LOG" || { tail -20 "$LOG" >&2; die "KAOS window was not mapped"; }

echo '[3/3] Decoding and checking the window framebuffer'
python3 - "$LOG" "$OUT" <<'PY'
import base64
import gzip
import re
import struct
import sys
from pathlib import Path

log, out = Path(sys.argv[1]), Path(sys.argv[2])
raw = log.read_bytes()
match = re.search(rb"KAOS_DESKT_CAPTURE_BEGIN\r?\n(.*?)KAOS_DESKT_CAPTURE_END", raw, re.S)
if not match:
    raise SystemExit("capture markers not found")
lines = [line.strip() for line in match.group(1).splitlines()]
lines = [line for line in lines if re.fullmatch(rb"[A-Za-z0-9+/=]+", line)]
if not lines:
    raise SystemExit("no base64 framebuffer payload found")
blob = gzip.decompress(base64.b64decode(b"".join(lines)))
out.write_bytes(blob)
if len(blob) < 100:
    raise SystemExit("XWD payload is too short")
vals = struct.unpack(">25I", blob[:100])
header, version, depth = vals[0], vals[1], vals[3]
width, height, ncolors = vals[4], vals[5], vals[19]
offset = header + ncolors * 12
pixels = blob[offset:offset + 200000]
print(f"XWD_HEADER={header} VERSION={version} DEPTH={depth} SIZE={width}x{height} NCOLORS={ncolors}")
print(f"XWD_BYTES={len(blob)} PIXEL_SAMPLE={len(pixels)} UNIQUE_BYTES={len(set(pixels))}")
assert (width, height) == (800, 600), "KAOS window did not fill the X display"
assert len(set(pixels)) > 20, "framebuffer appears blank"
PY

grep -m1 -E '[0-9]+ /usr/bin/kaos-session' "$LOG" || true
grep -m1 'KAOS_WINDOW_ID=' "$LOG"
grep -m1 'dimensions:' "$LOG"
echo "SERIAL_LOG=$LOG"
echo "XWD_OUTPUT=$OUT"
echo 'VISIBLE_DESKTOP_CAPTURE_VERIFIED=1'
