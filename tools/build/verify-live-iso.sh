#!/usr/bin/env bash
# Boot a KAOS live ISO under QEMU TCG and check its serial boot report.
# Usage: verify-live-iso.sh <image.iso>
set -euo pipefail

usage() {
    cat <<EOF
Usage: $(basename "$0") <image.iso>

Boots the ISO with QEMU TCG, a serial console and no display. The boot report
service in the live image prints KAOS_LIVE_BOOT=1 and the pid of kaos-session
once the shell smoke test is running. Build the image with
KAOS_LIVE_TEST_MODE=1 so the test-only reporter is included and powers off the
guest after reporting. The timeout can be changed with KAOS_BOOT_TIMEOUT
(seconds, default 300). TCG boot times vary by host load.
EOF
}

die() { echo "ERROR: $*" >&2; exit 1; }

ISO="${1:-}"
[[ -n "$ISO" && -f "$ISO" ]] || { usage; die "ISO path is required"; }
command -v qemu-system-x86_64 >/dev/null 2>&1 || die "qemu-system-x86_64 is missing"
TIMEOUT="${KAOS_BOOT_TIMEOUT:-300}"

LOG="$(mktemp)"
trap 'rm -f "$LOG"' EXIT

echo "[1/2] Booting $ISO for up to ${TIMEOUT}s"
timeout -s TERM "${TIMEOUT}s" qemu-system-x86_64 \
    -machine pc,accel=tcg -m 2048 -smp 2 \
    -cdrom "$ISO" -boot d -display none -monitor none \
    -serial "file:$LOG" -no-reboot || true

echo '[2/2] Checking serial boot report'
grep -q 'Linux version' "$LOG" || { tail -20 "$LOG" >&2; die "kernel did not boot"; }
grep -q 'localhost login: kaos' "$LOG" || { tail -20 "$LOG" >&2; die "live autologin did not complete"; }
grep -q 'KAOS_LIVE_BOOT=1' "$LOG" || { tail -20 "$LOG" >&2; die "boot report service did not run"; }
grep -Eq '[0-9]+ /usr/bin/kaos-session' "$LOG" || { tail -20 "$LOG" >&2; die "kaos-session did not start"; }

grep -A3 'KAOS_LIVE_BOOT=1' "$LOG" | head -4
echo 'LIVE_ISO_BOOT_VERIFIED=1'
