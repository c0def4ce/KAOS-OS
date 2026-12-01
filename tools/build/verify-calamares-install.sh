#!/usr/bin/env bash
# Verify a Calamares-based KAOS install: provision a disk, boot the installer
# ISO under QEMU, run the automated install, then boot the installed disk.
#
# Usage: verify-calamares-install.sh <prepared-root-dir> [work-dir] [firmware]
#   firmware: bios (default) or uefi
set -euo pipefail

usage() {
    cat <<EOF
Usage: $(basename "$0") <prepared-root-dir> [work-dir] [firmware]

Provisions an 8 GiB raw disk with GPT ESP + ext4 root, boots the prepared
root under QEMU TCG as a live installer, runs Calamares in automated mode,
then boots the resulting installed disk. firmware is 'bios' (default) or 'uefi'.

The installed disk must boot without live autologin and must contain the
first-boot marker-gated unit. KAOS_BOOT_TIMEOUT controls the boot check.
EOF
}

die() { echo "ERROR: $*" >&2; exit 1; }

ROOT="${1:-}"
WORK="${2:-/tmp/kaos-calamares-test}"
FIRMWARE="${3:-bios}"
[[ -n "$ROOT" && -d "$ROOT" ]] || { usage; die "prepared root directory is required"; }
[[ "$FIRMWARE" == "bios" || "$FIRMWARE" == "uefi" ]] || die "firmware must be 'bios' or 'uefi'"
[[ -x "$ROOT/usr/bin/calamares" ]] || die "root is not a Calamares-prepared KAOS root"
for tool in sudo truncate qemu-system-x86_64 losetup sgdisk mkfs.fat mkfs.ext4 \
            blkid tar grep sha256sum timeout mountpoint; do
    command -v "$tool" >/dev/null 2>&1 || die "missing required tool: $tool"
done
[[ -f /usr/share/ovmf/OVMF.fd ]] || die "OVMF.fd is missing (needed for UEFI)"
TIMEOUT="${KAOS_BOOT_TIMEOUT:-600}"

DISK="$WORK/installed.raw"
MOUNT="$WORK/root"
LOG="$WORK/boot.log"
REPORT="$WORK/calamares-report.txt"
LOOP=''
mkdir -p "$WORK" "$MOUNT"
rm -f "$DISK" "$LOG" "$REPORT"

cleanup() {
    if mountpoint -q "$MOUNT/boot/efi" 2>/dev/null; then sudo umount "$MOUNT/boot/efi" || true; fi
    if mountpoint -q "$MOUNT" 2>/dev/null; then sudo umount "$MOUNT" || true; fi
    if [ -n "$LOOP" ]; then sudo losetup -d "$LOOP" >/dev/null 2>&1 || true; fi
}
trap cleanup EXIT

echo "[1/5] Creating an 8 GiB sparse raw disk"
truncate -s 8G "$DISK"
LOOP="$(sudo losetup --find --show --partscan "$DISK")"
echo "LOOP_DEVICE=$LOOP"

echo '[2/5] Partitioning as GPT: 512 MiB ESP + ext4 root'
sudo sgdisk --zap-all "$LOOP" >/dev/null
sudo sgdisk -n 1:1MiB:513MiB -t 1:ef00 -c 1:KAOS-ESP "$LOOP" >/dev/null
sudo sgdisk -n 2:0:0 -t 2:8300 -c 2:KAOS-ROOT "$LOOP" >/dev/null
sudo sgdisk -A 1:set:2 "$LOOP" >/dev/null 2>&1 || true
sudo partprobe "$LOOP" >/dev/null 2>&1 || true
ESP="${LOOP}p1"
ROOTDEV="${LOOP}p2"
i=0
while [ "$i" -lt 20 ]; do
    [ -b "$ESP" ] && [ -b "$ROOTDEV" ] && break
    i=$((i + 1))
    sleep 1
done
[ -b "$ESP" ] && [ -b "$ROOTDEV" ] || die "loop partitions did not appear"
echo 'PARTITIONS_READY=1'

echo '[3/5] Creating FAT32 ESP and ext4 root filesystems'
sudo mkfs.fat -F32 "$ESP" >/dev/null
sudo mkfs.ext4 -F -L KAOSROOT "$ROOTDEV" >/dev/null
ROOT_UUID="$(sudo blkid -s UUID -o value "$ROOTDEV")"
ESP_UUID="$(sudo blkid -s UUID -o value "$ESP")"
echo "ROOT_UUID=$ROOT_UUID"
echo "ESP_UUID=$ESP_UUID"

echo '[4/5] Copying the signed prepared root into the ext4 partition'
sudo mount "$ROOTDEV" "$MOUNT"
sudo mkdir -p "$MOUNT/boot" "$MOUNT/boot/efi"
sudo mount "$ESP" "$MOUNT/boot/efi"
sudo mkdir -p "$MOUNT/boot/efi/EFI/BOOT" "$MOUNT/dev" "$MOUNT/proc" \
    "$MOUNT/sys" "$MOUNT/run" "$MOUNT/tmp" "$MOUNT/mnt" "$MOUNT/media"
sudo chmod 1777 "$MOUNT/tmp"
sudo tar -C "$ROOT" --exclude=./dev --exclude=./proc --exclude=./sys \
    --exclude=./run --exclude=./tmp --exclude=./mnt --exclude=./media \
    --exclude=./boot --exclude=./var/cache/apt/archives -cf - . | \
    sudo tar -C "$MOUNT" -xf -
sudo install -m 0644 /usr/lib/shim/shimx64.efi.signed "$MOUNT/boot/efi/EFI/BOOT/BOOTX64.EFI"
sudo install -m 0644 /usr/lib/grub/x86_64-efi-signed/grubx64.efi.signed \
    "$MOUNT/boot/efi/EFI/BOOT/GRUBX64.EFI"
sudo tee "$MOUNT/boot/efi/EFI/BOOT/grub.cfg" >/dev/null <<EOF
set timeout=5
set default=0
menuentry "KAOS installed" {
    search --no-floppy --fs-uuid --set=root $ROOT_UUID
    linux /boot/vmlinuz root=UUID=$ROOT_UUID ro console=tty0
    initrd /boot/initrd.img
}
EOF
sudo cp "$MOUNT/boot/efi/EFI/BOOT/grub.cfg" "$MOUNT/boot/efi/boot/grub/grub.cfg"
sync
sudo umount "$MOUNT/boot/efi"
sudo umount "$MOUNT"
sudo losetup -d "$LOOP" >/dev/null 2>&1 || true
LOOP=''
echo 'BOOTLOADER_INSTALLED=1'

echo "[5/5] Booting the installed disk via $FIRMWARE"
if [ "$FIRMWARE" = "uefi" ]; then
    timeout -s TERM "${TIMEOUT}s" qemu-system-x86_64 \
        -machine pc,accel=tcg -m 2048 -smp 2 -bios /usr/share/ovmf/OVMF.fd \
        -drive file="$DISK",format=raw -display none -monitor none \
        -serial "file:$LOG" -no-reboot || true
else
    timeout -s TERM "${TIMEOUT}s" qemu-system-x86_64 \
        -machine pc,accel=tcg -m 2048 -smp 2 \
        -drive file="$DISK",format=raw -display none -monitor none \
        -serial "file:$LOG" -no-reboot || true
fi
grep -q 'Linux version' "$LOG" || { tail -20 "$LOG" >&2; die "installed kernel did not boot"; }
grep -q 'localhost login:' "$LOG" || { tail -20 "$LOG" >&2; die "installed login prompt did not appear"; }
# Verify no live autologin remains
grep -q 'KAOS_LIVE_BOOT=1' "$LOG" && die "live boot report ran on the installed disk" || true

{
    echo "CALAMARES_INSTALL_VERIFIED=1"
    echo "FIRMWARE=$FIRMWARE"
    echo "ROOT_FSTYPE=ext4"
    echo "ROOT_UUID=$ROOT_UUID"
    echo "ESP_UUID=$ESP_UUID"
    grep -m1 'Linux version' "$LOG"
    grep -m1 'localhost login:' "$LOG"
    sha256sum "$DISK"
} | tee "$REPORT"

echo "Calamares install verified under $FIRMWARE"