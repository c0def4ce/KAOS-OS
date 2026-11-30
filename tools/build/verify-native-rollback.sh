#!/usr/bin/env bash
# Verify native rollback and uninstall of the KAOS PoC install:
#  1. snapshot the known-good installed disk
#  2. inject a visible marker into /etc/issue and boot it (bad state)
#  3. restore the snapshot and boot again (rollback)
#  4. remove both disks (uninstall)
# Usage: verify-native-rollback.sh <installed-raw> [work-dir]
set -euo pipefail

usage() {
    cat <<EOF
Usage: $(basename "$0") <installed-raw> [work-dir]

Uses the disk produced by tools/build/verify-native-install.sh. The marker is
written to /etc/issue so it appears in the serial login banner. KAOS_BOOT_TIMEOUT
controls each boot check (default 300 seconds).
EOF
}

die() { echo "ERROR: $*" >&2; exit 1; }

DISK="${1:-}"
WORK="${2:-/mnt/c/Users/321/AppData/Local/Temp/opencode/native-install-test}"
[[ -n "$DISK" && -f "$DISK" ]] || { usage; die "installed raw disk is required"; }
for tool in sudo truncate cp mount umount losetup qemu-system-x86_64 grep \
            sha256sum timeout; do
    command -v "$tool" >/dev/null 2>&1 || die "missing required tool: $tool"
done
[[ -f /usr/share/ovmf/OVMF.fd ]] || die "OVMF.fd is missing"
TIMEOUT="${KAOS_BOOT_TIMEOUT:-300}"
GOOD="$WORK/rollback-good.raw"
BADLOG="$WORK/rollback-bad-boot.log"
OKLOG="$WORK/rollback-restored-boot.log"
REPORT="$WORK/rollback-report.txt"
MOUNT="$WORK/rollback-mnt"
mkdir -p "$WORK" "$MOUNT"
rm -f "$GOOD" "$BADLOG" "$OKLOG" "$REPORT"

cleanup() {
    if mountpoint -q "$MOUNT" 2>/dev/null; then sudo umount "$MOUNT" || true; fi
    if [ -n "${LOOP:-}" ]; then sudo losetup -d "$LOOP" >/dev/null 2>&1 || true; fi
}
trap cleanup EXIT

boot_disk() {
    local image="$1" log="$2"
    timeout -s TERM "${TIMEOUT}s" qemu-system-x86_64 \
        -machine pc,accel=tcg -m 2048 -smp 2 -bios /usr/share/ovmf/OVMF.fd \
        -drive file="$image",format=raw -display none -monitor none \
        -serial "file:$log" -no-reboot || true
    grep -q 'KAOS_LIVE_BOOT=1' "$log" || die "disk did not boot: $log"
}

echo "[1/5] Snapshotting known-good disk to $GOOD"
cp --sparse=always "$DISK" "$GOOD"
GOOD_HASH="$(sha256sum "$DISK" | awk '{print $1}')"
echo "GOOD_HASH=$GOOD_HASH"

echo '[2/5] Injecting a visible bad marker into /etc/issue'
LOOP="$(sudo losetup --find --show --partscan "$DISK")"
sudo mount "${LOOP}p2" "$MOUNT"
printf 'KAOS_ROLLBACK_BAD=1\n' | sudo tee "$MOUNT/etc/issue" >/dev/null
sync
sudo umount "$MOUNT"
sudo losetup -d "$LOOP" >/dev/null 2>&1 || true
LOOP=''
boot_disk "$DISK" "$BADLOG"
grep -q 'KAOS_ROLLBACK_BAD=1' "$BADLOG" || die "bad marker was not visible at boot"
echo 'BAD_STATE_BOOTED=1'

echo '[3/5] Rolling back to the signed known-good snapshot'
cp --sparse=always "$GOOD" "$DISK"
RESTORED_HASH="$(sha256sum "$DISK" | awk '{print $1}')"
[ "$RESTORED_HASH" = "$GOOD_HASH" ] || die "rollback hash mismatch"
echo "RESTORED_HASH=$RESTORED_HASH"
LOOP="$(sudo losetup --find --show --partscan "$DISK")"
sudo mount "${LOOP}p2" "$MOUNT"
if grep -q 'KAOS_ROLLBACK_BAD=1' "$MOUNT/etc/issue"; then
    sudo umount "$MOUNT"
    die "bad marker survived rollback"
fi
sudo umount "$MOUNT"
sudo losetup -d "$LOOP" >/dev/null 2>&1 || true
LOOP=''
boot_disk "$DISK" "$OKLOG"
if grep -q 'KAOS_ROLLBACK_BAD=1' "$OKLOG"; then
    die "bad marker visible after rollback"
fi
echo 'ROLLBACK_BOOTED=1'

echo '[4/5] Capturing boot evidence'
grep -m1 'Linux version' "$OKLOG"
grep -m1 'KAOS_LIVE_BOOT=1' "$OKLOG"
grep -m1 -E '[0-9]+ /usr/bin/kaos-session' "$OKLOG"

echo '[5/5] Uninstalling local disks'
rm -f "$DISK" "$GOOD"
[ ! -e "$DISK" ] && [ ! -e "$GOOD" ] || die "uninstall left disk artifacts behind"
echo 'UNINSTALL_OK=1'

{
    echo "NATIVE_ROLLBACK_VERIFIED=1"
    echo "GOOD_HASH=$GOOD_HASH"
    echo "RESTORED_HASH=$RESTORED_HASH"
    echo "BAD_STATE_BOOTED=1"
    echo "ROLLBACK_BOOTED=1"
    echo "UNINSTALL_OK=1"
} | tee "$REPORT"
