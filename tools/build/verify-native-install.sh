#!/usr/bin/env bash
# Verify the KAOS native install path: provision a real ext4 root plus EFI
# system partition into a scratch qcow2 from the signed prepared root, then
# boot that disk under OVMF/EFI with QEMU TCG.
#
# Usage: verify-native-install.sh <prepared-root-dir> [work-dir]
set -euo pipefail

usage() {
    cat <<EOF
Usage: $(basename "$0") <prepared-root-dir> [work-dir]

Provisions an 8 GiB raw disk with a GPT ESP + ext4 root using a loop device,
copies the prepared KAOS root into it, installs the signed shim/GRUB EFI chain,
then boots from that disk through OVMF. KAOS_BOOT_TIMEOUT controls the boot
check (default 300 seconds). The disk is a local-only artifact.
EOF
}

die() { echo "ERROR: $*" >&2; exit 1; }

ROOT="${1:-}"
WORK="${2:-/tmp/kaos-native-install-test}"
[[ -n "$ROOT" && -d "$ROOT" ]] || { usage; die "prepared root directory is required"; }
[[ -x "$ROOT/usr/bin/kaos-session" ]] || die "root is not a prepared KAOS root"
for tool in sudo truncate qemu-system-x86_64 losetup sgdisk mkfs.fat mkfs.ext4 \
            blkid tar grep sha256sum timeout mountpoint; do
    command -v "$tool" >/dev/null 2>&1 || die "missing required tool: $tool"
done
[[ -f /usr/share/ovmf/OVMF.fd ]] || die "OVMF.fd is missing"
[[ -f /usr/lib/shim/shimx64.efi.signed ]] || die "signed shim is missing"
[[ -f /usr/lib/grub/x86_64-efi-signed/grubx64.efi.signed ]] || die "signed GRUB is missing"
TIMEOUT="${KAOS_BOOT_TIMEOUT:-300}"
PROFILE="${KAOS_INSTALL_PROFILE:-live}"
case "$PROFILE" in
    live|installed) ;;
    *) die "KAOS_INSTALL_PROFILE must be 'live' or 'installed'" ;;
esac
REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"

DISK="$WORK/installed.raw"
MOUNT="$WORK/root"
LOG="$WORK/installed-boot.log"
REPORT="$WORK/install-report.txt"
LOOP=''
mkdir -p "$WORK" "$MOUNT"
rm -f "$DISK" "$LOG" "$REPORT"

cleanup() {
    if mountpoint -q "$MOUNT/boot/efi" 2>/dev/null; then sudo umount "$MOUNT/boot/efi" || true; fi
    if mountpoint -q "$MOUNT" 2>/dev/null; then sudo umount "$MOUNT" || true; fi
    if [ -n "$LOOP" ]; then sudo losetup -d "$LOOP" >/dev/null 2>&1 || true; fi
}
trap cleanup EXIT

KERNEL="$(find "$ROOT/boot" -maxdepth 1 -type f -name 'vmlinuz-*' | sort -V | tail -1)"
INITRD="$(find "$ROOT/boot" -maxdepth 1 -type f -name 'initrd.img-*' | sort -V | tail -1)"
[[ -n "$KERNEL" && -f "$KERNEL" ]] || die "no generic kernel found"
[[ -n "$INITRD" && -f "$INITRD" ]] || die "no initrd found"

FREE_K="$(df -Pk "$(dirname "$DISK")" | awk 'NR==2 {print $4}')"
[ "${FREE_K:-0}" -ge 5000000 ] || die "work directory needs at least 5 GiB free"

echo "[1/6] Creating an 8 GiB sparse raw disk at $DISK"
truncate -s 8G "$DISK"
LOOP="$(sudo losetup --find --show --partscan "$DISK")"
echo "LOOP_DEVICE=$LOOP"

echo '[2/6] Partitioning as GPT: 512 MiB ESP + ext4 root'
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

echo '[3/6] Creating FAT32 ESP and ext4 root filesystems'
sudo mkfs.fat -F32 "$ESP" >/dev/null
sudo mkfs.ext4 -F -L KAOSROOT "$ROOTDEV" >/dev/null
ROOT_UUID="$(sudo blkid -s UUID -o value "$ROOTDEV")"
ESP_UUID="$(sudo blkid -s UUID -o value "$ESP")"
ROOT_FSTYPE="$(sudo blkid -s TYPE -o value "$ROOTDEV")"
[ "$ROOT_FSTYPE" = ext4 ] || die "root filesystem is $ROOT_FSTYPE, not ext4"
echo "ROOT_FSTYPE=$ROOT_FSTYPE"
echo "ROOT_UUID=$ROOT_UUID"
echo "ESP_UUID=$ESP_UUID"

echo '[4/6] Copying the signed prepared root into the ext4 partition'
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
sudo install -m 0644 "$KERNEL" "$MOUNT/boot/vmlinuz"
sudo install -m 0644 "$INITRD" "$MOUNT/boot/initrd.img"
sudo tee "$MOUNT/etc/fstab" >/dev/null <<EOF
UUID=$ROOT_UUID / ext4 defaults 0 1
UUID=$ESP_UUID /boot/efi vfat umask=0077 0 1
EOF
echo 'ROOTFS_COPIED=1'
if [ "$PROFILE" = installed ]; then
    echo "[4b/6] Finalizing the copied root as an installed system"
    sudo "$REPO_ROOT/tools/build/finalize-installed-root.sh" "$MOUNT"
fi

echo '[5/6] Installing the signed EFI bootloader chain'
sudo install -m 0644 /usr/lib/shim/shimx64.efi.signed "$MOUNT/boot/efi/EFI/BOOT/BOOTX64.EFI"
sudo install -m 0644 /usr/lib/grub/x86_64-efi-signed/grubx64.efi.signed \
    "$MOUNT/boot/efi/EFI/BOOT/GRUBX64.EFI"
sudo tee "$MOUNT/boot/efi/EFI/BOOT/grub.cfg" >/dev/null <<EOF
set timeout=5
set default=0
menuentry "KAOS installed" {
    search --no-floppy --fs-uuid --set=root $ROOT_UUID
    linux /boot/vmlinuz root=UUID=$ROOT_UUID ro console=ttyS0,115200n8 console=tty0
    initrd /boot/initrd.img
}
EOF
sudo mkdir -p "$MOUNT/boot/efi/boot/grub" "$MOUNT/etc/systemd/system/multi-user.target.wants"
if [ "$PROFILE" = installed ]; then
    # /dev/console is the last console= argument, so the serial pipe carries the prompts.
    sudo sed -i 's/console=ttyS0,115200n8 console=tty0/console=tty0 console=ttyS0,115200n8/' \
        "$MOUNT/boot/efi/EFI/BOOT/grub.cfg"
fi
sudo cp "$MOUNT/boot/efi/EFI/BOOT/grub.cfg" "$MOUNT/boot/efi/boot/grub/grub.cfg"
if [ "$PROFILE" != installed ]; then
    sudo ln -sf /etc/systemd/system/kaos-live-report.service \
        "$MOUNT/etc/systemd/system/multi-user.target.wants/kaos-live-report.service"
fi
sync
sudo umount "$MOUNT/boot/efi"
sudo umount "$MOUNT"
sudo losetup -d "$LOOP" >/dev/null 2>&1 || true
LOOP=''
echo 'BOOTLOADER_INSTALLED=1'

if [ "$PROFILE" = installed ]; then
    echo '[6/6] First boot and reboot of the installed disk via OVMF/EFI'
    FIRST_TIMEOUT="${KAOS_FIRSTBOOT_TIMEOUT:-900}"
    python3 "$REPO_ROOT/tools/build/drive-installed-firstboot.py" \
        "$DISK" /usr/share/ovmf/OVMF.fd "$WORK" "$FIRST_TIMEOUT" \
        > "$WORK/first-boot-driver.json" || { cat "$WORK/first-boot-driver.json" >&2; die "first boot driver failed"; }
    FIRST_LOG="$WORK/first-boot.log"
    SECOND_LOG="$WORK/second-boot.log"
    grep -q 'Linux version' "$FIRST_LOG" || die "installed kernel did not boot"
    grep -q 'KAOS_FIRSTBOOT=started' "$FIRST_LOG" || die "KAOS first-boot unit did not start"
    grep -q 'KAOS_FIRSTBOOT=user-created' "$FIRST_LOG" || die "first-boot user was not created"
    grep -q 'KAOS_FIRSTBOOT=firewall-active' "$FIRST_LOG" || die "firewall was not enabled"
    grep -q 'KAOS_FIRSTBOOT=updates-enabled' "$FIRST_LOG" || die "automatic updates were not enabled"
    grep -q 'KAOS_FIRSTBOOT=complete' "$FIRST_LOG" || die "first-boot marker was not written"
    grep -q 'localhost login:' "$SECOND_LOG" || die "reboot did not reach a login prompt"
    grep -q 'KAOS_FIRSTBOOT=started' "$SECOND_LOG" && die "first-boot setup ran again after the marker existed" || true
    grep -q 'localhost login: kaos' "$FIRST_LOG" "$SECOND_LOG" && die "autologin is still enabled" || true
    grep -q 'KAOS_LIVE_BOOT=1' "$FIRST_LOG" "$SECOND_LOG" && die "live boot report ran on the installed disk" || true
    {
        echo "FIRSTBOOT_INSTALL_VERIFIED=1"
        echo "ROOT_FSTYPE=$ROOT_FSTYPE"
        echo "ROOT_UUID=$ROOT_UUID"
        echo "ESP_UUID=$ESP_UUID"
        echo "BOOT_MODE=OVMF-EFI"
        grep -m1 'Linux version' "$FIRST_LOG"
        grep -m1 'KAOS_FIRSTBOOT=complete' "$FIRST_LOG"
        grep -m1 'localhost login:' "$SECOND_LOG"
        sha256sum "$DISK"
    } | tee "$REPORT"
    exit 0
fi

echo '[6/6] Booting the installed disk via OVMF/EFI'
timeout -s TERM "${TIMEOUT}s" qemu-system-x86_64 \
    -machine pc,accel=tcg -m 2048 -smp 2 -bios /usr/share/ovmf/OVMF.fd \
    -drive file="$DISK",format=raw -display none -monitor none \
    -serial "file:$LOG" -no-reboot || true
grep -q 'Linux version' "$LOG" || { tail -20 "$LOG" >&2; die "installed kernel did not boot"; }
grep -q 'localhost login: kaos' "$LOG" || { tail -20 "$LOG" >&2; die "installed autologin did not complete"; }
grep -q 'KAOS_LIVE_BOOT=1' "$LOG" || { tail -20 "$LOG" >&2; die "installed boot report did not run"; }
grep -Eq '[0-9]+ /usr/bin/kaos-session' "$LOG" || { tail -20 "$LOG" >&2; die "installed kaos-session did not start"; }

{
    echo "NATIVE_INSTALL_VERIFIED=1"
    echo "ROOT_FSTYPE=$ROOT_FSTYPE"
    echo "ROOT_UUID=$ROOT_UUID"
    echo "ESP_UUID=$ESP_UUID"
    echo "BOOT_MODE=OVMF-EFI"
    grep -m1 'Linux version' "$LOG"
    grep -A3 -m1 'KAOS_LIVE_BOOT=1' "$LOG"
    grep -m1 -E '[0-9]+ /usr/bin/kaos-session' "$LOG"
    sha256sum "$DISK"
} | tee "$REPORT"
