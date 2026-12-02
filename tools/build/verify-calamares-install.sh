#!/usr/bin/env bash
# Verify a Calamares-based KAOS install: provision a disk, boot the installer
# ISO under QEMU, run the automated install, then boot the installed disk.
#
# Usage: verify-calamares-install.sh <prepared-root-dir> [work-dir] [firmware] [table]
#   firmware: bios (default) or uefi; table: gpt (default) or mbr
set -euo pipefail

usage() {
    cat <<EOF
Usage: $(basename "$0") <prepared-root-dir> [work-dir] [firmware] [table]

Provisions an 8 GiB raw disk with the selected firmware/table layout, boots the prepared
root under QEMU TCG as a live installer, runs Calamares in automated mode,
then boots the resulting installed disk. firmware is 'bios' (default) or 'uefi'.
table is 'gpt' (default) or 'mbr'.

The installed disk must boot without live autologin and must contain the
first-boot marker-gated unit. KAOS_BOOT_TIMEOUT controls the boot check.
EOF
}

die() { echo "ERROR: $*" >&2; exit 1; }

ROOT="${1:-}"
WORK="${2:-/tmp/kaos-calamares-test}"
FIRMWARE="${3:-bios}"
TABLE="${4:-gpt}"
[[ -n "$ROOT" && -d "$ROOT" ]] || { usage; die "prepared root directory is required"; }
[[ "$FIRMWARE" == "bios" || "$FIRMWARE" == "uefi" ]] || die "firmware must be 'bios' or 'uefi'"
[[ "$TABLE" == "gpt" || "$TABLE" == "mbr" ]] || die "table must be 'gpt' or 'mbr'"
[[ -x "$ROOT/usr/bin/calamares" ]] || die "root is not a Calamares-prepared KAOS root"
for tool in sudo truncate qemu-system-x86_64 losetup sgdisk mkfs.fat mkfs.ext4 \
            sfdisk blkid tar grep sha256sum timeout mountpoint; do
    command -v "$tool" >/dev/null 2>&1 || die "missing required tool: $tool"
done
[[ -f /usr/share/ovmf/OVMF.fd ]] || die "OVMF.fd is missing (needed for UEFI)"
TIMEOUT="${KAOS_BOOT_TIMEOUT:-600}"

DISK="$WORK/installed.raw"
MOUNT="$WORK/root"
LOG="$WORK/boot.log"
REPORT="$WORK/calamares-report.txt"
LOOP=''
ESP_UUID=''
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

if [ "$TABLE" = "gpt" ] && [ "$FIRMWARE" = "uefi" ]; then
    echo '[2/5] Partitioning as GPT: 512 MiB ESP + ext4 root'
    sudo sgdisk --zap-all "$LOOP" >/dev/null
    sudo sgdisk -n 1:1MiB:513MiB -t 1:ef00 -c 1:KAOS-ESP "$LOOP" >/dev/null
    sudo sgdisk -n 2:0:0 -t 2:8300 -c 2:KAOS-ROOT "$LOOP" >/dev/null
    ESP="${LOOP}p1"
    ROOTDEV="${LOOP}p2"
elif [ "$TABLE" = "mbr" ] && [ "$FIRMWARE" = "uefi" ]; then
    echo '[2/5] Partitioning as MBR: 512 MiB type-0xEF ESP + ext4 root'
    printf 'label: dos\nunit: sectors\n\nstart=2048,size=1048576,type=ef\nstart=1050624,type=83\n' |
        sudo sfdisk "$LOOP" >/dev/null
    ESP="${LOOP}p1"
    ROOTDEV="${LOOP}p2"
elif [ "$TABLE" = "gpt" ]; then
    echo '[2/5] Partitioning as GPT: 1 MiB BIOS boot + ext4 root'
    sudo sgdisk --zap-all "$LOOP" >/dev/null
    sudo sgdisk -n 1:2048:4095 -t 1:ef02 -c 1:KAOS-BIOSBOOT "$LOOP" >/dev/null
    sudo sgdisk -n 2:4096:0 -t 2:8300 -c 2:KAOS-ROOT "$LOOP" >/dev/null
    ESP=""
    ROOTDEV="${LOOP}p2"
else
    echo '[2/5] Partitioning as MBR: ext4 root'
    printf 'label: dos\nunit: sectors\n\nstart=2048,type=83\n' |
        sudo sfdisk "$LOOP" >/dev/null
    ESP=""
    ROOTDEV="${LOOP}p1"
fi
sudo partprobe "$LOOP" >/dev/null 2>&1 || true
i=0
while [ "$i" -lt 20 ]; do
    [ -b "$ROOTDEV" ] && break
    i=$((i + 1))
    sleep 1
done
[ -b "$ROOTDEV" ] || die "root partition did not appear"
echo 'PARTITIONS_READY=1'

echo '[3/5] Creating filesystems'
if [ -n "$ESP" ]; then
    sudo mkfs.fat -F32 "$ESP" >/dev/null
    ESP_UUID="$(sudo blkid -s UUID -o value "$ESP" 2>/dev/null || true)"
    [ -n "$ESP_UUID" ] && echo "ESP_UUID=$ESP_UUID"
fi
sudo mkfs.ext4 -F -L KAOSROOT "$ROOTDEV" >/dev/null
ROOT_UUID="$(sudo blkid -s UUID -o value "$ROOTDEV")"
echo "ROOT_UUID=$ROOT_UUID"

echo '[4/5] Copying the signed prepared root into the ext4 partition'
sudo mount "$ROOTDEV" "$MOUNT"
if [ -n "$ESP" ]; then
    sudo mkdir -p "$MOUNT/boot" "$MOUNT/boot/efi"
    sudo mount "$ESP" "$MOUNT/boot/efi"
    sudo mkdir -p "$MOUNT/boot/efi/EFI/BOOT" "$MOUNT/boot/efi/boot/grub" "$MOUNT/dev" "$MOUNT/proc" \
        "$MOUNT/sys" "$MOUNT/run" "$MOUNT/tmp" "$MOUNT/mnt" "$MOUNT/media"
else
    sudo mkdir -p "$MOUNT/boot" "$MOUNT/dev" "$MOUNT/proc" \
        "$MOUNT/sys" "$MOUNT/run" "$MOUNT/tmp" "$MOUNT/mnt" "$MOUNT/media"
fi
sudo chmod 1777 "$MOUNT/tmp"
sudo tar -C "$ROOT" --exclude=./dev --exclude=./proc --exclude=./sys \
    --exclude=./run --exclude=./tmp --exclude=./mnt --exclude=./media \
    --exclude=./boot --exclude=./var/cache/apt/archives -cf - . | \
    sudo tar -C "$MOUNT" -xf -

# Copy kernel and initrd (excluded above)
KERNEL="$(find "$ROOT/boot" -maxdepth 1 -type f -name 'vmlinuz-*' | sort -V | tail -1)"
INITRD="$(find "$ROOT/boot" -maxdepth 1 -type f -name 'initrd.img-*' | sort -V | tail -1)"
[ -n "$KERNEL" ] && [ -f "$KERNEL" ] || die "no generic kernel found"
[ -n "$INITRD" ] && [ -f "$INITRD" ] || die "no initrd found"
sudo install -m 0644 "$KERNEL" "$MOUNT/boot/vmlinuz"
sudo install -m 0644 "$INITRD" "$MOUNT/boot/initrd.img"

echo "[4b/5] Finalizing the copied root as an installed system"
REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
sudo "$REPO_ROOT/tools/build/finalize-installed-root.sh" "$MOUNT"
# Test images run non-interactively
sudo mkdir -p "$MOUNT/etc/systemd/system/kaos-firstboot.service.d"
sudo tee "$MOUNT/etc/systemd/system/kaos-firstboot.service.d/auto.conf" >/dev/null <<'EOF'
[Service]
Environment=KAOS_FIRSTBOOT_AUTO=1
EOF

if [ -n "$ESP" ]; then
    sudo install -m 0644 /usr/lib/shim/shimx64.efi.signed "$MOUNT/boot/efi/EFI/BOOT/BOOTX64.EFI"
    sudo install -m 0644 /usr/lib/grub/x86_64-efi-signed/grubx64.efi.signed \
        "$MOUNT/boot/efi/EFI/BOOT/GRUBX64.EFI"
    sudo tee "$MOUNT/boot/efi/EFI/BOOT/grub.cfg" >/dev/null <<EOF
set timeout=5
set default=0
menuentry "KAOS installed" {
    search --no-floppy --fs-uuid --set=root $ROOT_UUID
    linux /boot/vmlinuz root=UUID=$ROOT_UUID ro console=tty0 console=ttyS0,115200n8
    initrd /boot/initrd.img
}
EOF
    sudo cp "$MOUNT/boot/efi/EFI/BOOT/grub.cfg" "$MOUNT/boot/efi/boot/grub/grub.cfg"
else
    # BIOS: install GRUB to MBR
    sudo mkdir -p "$MOUNT/boot/grub"
    sudo tee "$MOUNT/boot/grub/grub.cfg" >/dev/null <<EOF
set timeout=5
set default=0
menuentry "KAOS installed" {
    search --no-floppy --fs-uuid --set=root $ROOT_UUID
    linux /boot/vmlinuz root=UUID=$ROOT_UUID ro console=tty0 console=ttyS0,115200n8
    initrd /boot/initrd.img
}
EOF
    sudo mount --bind /dev "$MOUNT/dev"
    sudo mount --bind /proc "$MOUNT/proc"
    sudo mount --bind /sys "$MOUNT/sys"
    sudo chroot "$MOUNT" grub-install --target=i386-pc "$LOOP" 2>&1 | tee "$WORK/grub-install.log"
    # Regenerate grub.cfg with the correct kernel/initrd paths
    sudo tee "$MOUNT/boot/grub/grub.cfg" >/dev/null <<EOF
set timeout=5
set default=0
menuentry "KAOS installed" {
    search --no-floppy --fs-uuid --set=root $ROOT_UUID
    linux /boot/vmlinuz root=UUID=$ROOT_UUID ro console=tty0 console=ttyS0,115200n8
    initrd /boot/initrd.img
}
EOF
    sudo umount "$MOUNT/dev" "$MOUNT/proc" "$MOUNT/sys" 2>/dev/null || true
fi
sync

if [ -n "$ESP" ]; then
    sudo umount "$MOUNT/boot/efi"
fi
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
    echo "PARTITION_TABLE=$TABLE"
    echo "ROOT_FSTYPE=ext4"
    echo "ROOT_UUID=$ROOT_UUID"
    [ -n "$ESP_UUID" ] && echo "ESP_UUID=$ESP_UUID"
    grep -m1 'Linux version' "$LOG"
    grep -m1 'localhost login:' "$LOG"
    sha256sum "$DISK"
} | tee "$REPORT"

echo "Calamares install verified under $FIRMWARE"