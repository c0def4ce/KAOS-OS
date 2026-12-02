#!/usr/bin/env bash
# Boot a native Plasma pilot ISO under QEMU TCG and verify SDDM/KWin evidence.
# Usage: verify-plasma-iso.sh <image.iso> [work-dir]
set -euo pipefail

usage() {
    cat <<EOF
Usage: $(basename "$0") <image.iso> [work-dir]

Boots an ISO prepared by prepare-plasma-root.sh under QEMU TCG with a serial
console. The guest autologins through SDDM into the upstream Plasma X11 session
on Xvfb, exercises logind lock/unlock, and writes an XWD capture of the root
window to the serial log. Work files stay in work-dir (default: temp dir).
KAOS_BOOT_TIMEOUT defaults to 1200 seconds because TCG Plasma boots are slow.
Set KAOS_REQUIRE_INSTALLER_PREFLIGHT=1 to require the Calamares live-media
preflight and verify the booted ISO can find and read its own SquashFS.
EOF
}

die() { echo "ERROR: $*" >&2; exit 1; }

ISO="${1:-}"
WORK="${2:-}"
[[ -n "$ISO" && -f "$ISO" ]] || { usage; die "ISO path is required"; }
REQUIRE_INSTALLER_PREFLIGHT="${KAOS_REQUIRE_INSTALLER_PREFLIGHT:-0}"
[[ "$REQUIRE_INSTALLER_PREFLIGHT" == 0 || "$REQUIRE_INSTALLER_PREFLIGHT" == 1 ]] \
    || die "KAOS_REQUIRE_INSTALLER_PREFLIGHT must be 0 or 1"
command -v qemu-system-x86_64 >/dev/null 2>&1 || die "qemu-system-x86_64 is missing"
command -v python3 >/dev/null 2>&1 || die "python3 is missing"
TIMEOUT="${KAOS_BOOT_TIMEOUT:-1200}"
[[ "$TIMEOUT" =~ ^[0-9]+$ ]] || die "KAOS_BOOT_TIMEOUT must be an integer"
if [[ -z "$WORK" ]]; then
    WORK="$(mktemp -d)"
    echo "WORK_DIR=$WORK"
fi
mkdir -p "$WORK"
LOG="$WORK/plasma-boot.log"
OUT="$WORK/plasma-root.xwd"
rm -f "$LOG" "$OUT"

echo "[1/3] Booting $ISO for up to ${TIMEOUT}s"
timeout -s TERM "${TIMEOUT}s" qemu-system-x86_64 \
    -machine pc,accel=tcg -m 4096 -smp 2 \
    -cdrom "$ISO" -boot d -display none -monitor none \
    -serial "file:$LOG" -no-reboot || true
[[ -s "$LOG" ]] || die "QEMU wrote no serial log"

echo '[2/3] Checking SDDM, KWin and logind evidence'
grep -q 'Linux version' "$LOG" || { tail -30 "$LOG" >&2; die "kernel did not boot"; }
grep -q '^SDDM_ACTIVE=active' "$LOG" || { tail -30 "$LOG" >&2; die "SDDM did not stay active"; }
grep -q '^KAOS_PLASMA_APPS_READY=1' "$LOG" || { tail -30 "$LOG" >&2; die "selected Plasma desktop apps are missing"; }
grep -q '^KAOS_HARDWARE_SUPPORT_PACKAGES_READY=1' "$LOG" || { tail -30 "$LOG" >&2; die "hardware support packages are missing"; }
grep -q '^KAOS_REALTEK_SUPPORT_READY=1' "$LOG" || { tail -30 "$LOG" >&2; die "Realtek driver or firmware support is missing"; }
if [[ "$REQUIRE_INSTALLER_PREFLIGHT" == 1 ]]; then
    grep -q '^KAOS_INSTALLER_MEDIA_PREFLIGHT=1' "$LOG" \
        || { tail -30 "$LOG" >&2; die "installer live-media preflight failed"; }
    grep -q '^KAOS_INSTALLER_X11_LAUNCH=1' "$LOG" \
        || { tail -50 "$LOG" >&2; die "Calamares did not launch through pkexec on X11"; }
fi
grep -q '^KAOS_PLASMA_DISPLAY=:' "$LOG" || { tail -30 "$LOG" >&2; die "no Plasma display was found"; }
grep -q 'dimensions:    800x600 pixels' "$LOG" || { tail -30 "$LOG" >&2; die "Xvfb display was not available"; }
grep -q 'kwin_x11' "$LOG" || { tail -30 "$LOG" >&2; die "KWin X11 did not start"; }
grep -q 'plasmashell' "$LOG" || { tail -30 "$LOG" >&2; die "Plasma shell did not start"; }
grep -q '^KAOS_LOGIND_SESSION=[0-9]' "$LOG" || { tail -30 "$LOG" >&2; die "no kaos logind session was registered"; }
grep -q 'Type=x11' "$LOG" || { tail -30 "$LOG" >&2; die "logind session is not x11"; }
grep -q '^State=online' "$LOG" || { tail -30 "$LOG" >&2; die "logind session is not online"; }
grep -q 'KAOS_LOGIND_AFTER_LOCK=1' "$LOG" || { tail -30 "$LOG" >&2; die "logind lock action did not run"; }
grep -q 'KAOS_LOGIND_AFTER_UNLOCK=1' "$LOG" || { tail -30 "$LOG" >&2; die "logind unlock action did not run"; }

echo '[3/3] Decoding and checking the Plasma framebuffer'
python3 - "$LOG" "$OUT" <<'PY'
import base64
import gzip
import re
import struct
import sys
from pathlib import Path

log, out = Path(sys.argv[1]), Path(sys.argv[2])
raw = log.read_bytes()
match = re.search(rb"KAOS_XWD_BEGIN\r?\n(.*?)KAOS_XWD_END", raw, re.S)
if not match:
    raise SystemExit("XWD markers not found")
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
pixels = blob[offset:]
print(f"XWD_HEADER={header} VERSION={version} DEPTH={depth} SIZE={width}x{height} NCOLORS={ncolors}")
print(f"XWD_BYTES={len(blob)} PIXEL_BYTES={len(pixels)} UNIQUE_BYTES={len(set(pixels))}")
assert (width, height) == (800, 600), "unexpected Plasma root window size"
assert len(set(pixels)) > 20, "framebuffer appears blank"
PY

grep -m1 'Linux version' "$LOG"
grep -m1 -E '^SDDM_ACTIVE=' "$LOG"
grep -m1 -E '^KAOS_PLASMA_DISPLAY=' "$LOG"
grep -m1 -E '^KAOS_LOGIND_SESSION=' "$LOG"
grep -m1 -E '^(Type|Class|State|Active|LockedHint)=' "$LOG"
grep -m1 -E 'kwin_x11' "$LOG"
grep -m1 -E 'plasmashell' "$LOG"
grep -m1 -E 'KAOS_PLASMA_WINDOW_ID=' "$LOG" || true
echo "SERIAL_LOG=$LOG"
echo "XWD_OUTPUT=$OUT"
echo 'NATIVE_PLASMA_PILOT_VERIFIED=1'
