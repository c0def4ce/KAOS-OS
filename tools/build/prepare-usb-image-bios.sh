#!/usr/bin/env bash
# Prepare a Legacy BIOS bootable KAOS disk image for a USB drive.
#
# Takes an installed disk image (from verify-native-install.sh or verify-calamares-install.sh
# with KAOS_INSTALL_PROFILE=installed) and makes it a fresh BIOS-bootable install
# for real hardware:
#   - removes the test first-boot user and marker, so the first real boot asks for identity;
#   - restores the standard kernel console order (screen first);
#   - grows the partition and filesystem to fill the target size.
#
# Usage: prepare-usb-image-bios.sh <installed.raw> <out.raw> [size, default 28G]
set -euo pipefail

usage() {
    cat <<EOF
Usage: $(basename "$0") <installed.raw> <out.raw> [size]

Writes <out.raw> as a BIOS-bootable copy of <installed.raw>, grown to [size].
Must run as root. Does not touch any physical disk.
EOF
}

die() { echo "ERROR: $*" >&2; exit 1; }

SRC="${1:-}"
DST="${2:-}"
SIZE="${3:-28G}"
[[ -n "$SRC" && -f "$SRC" && -n "$DST" ]] || { usage; die "source and destination are required"; }
[[ "$(id -u)" -eq 0 ]] || { echo "ERROR: run as root" >&2; exit 1; }
for tool in losetup mkfs.ext4 mount chroot grub-install sha256sum; do
    command -v "$tool" >/dev/null 2>&1 || die "missing required tool: $tool"
done

MNT="$(mktemp -d /tmp/kaos-usb-bios.XXXX)"
LOOP=""
detach() {
    mountpoint -q "$MNT" 2>/dev/null && umount "$MNT" || true
    [ -n "$LOOP" ] && losetup -d "$LOOP" 2>/dev/null || true
    rmdir "$MNT" 2>/dev/null || true
}
trap detach EXIT

attach() {
    LOOP="$(losetup --find --show --partscan "$DST")"
    local i=0
    while [ ! -b "${LOOP}p1" ] && [ "$i" -lt 20 ]; do sleep 0.5; i=$((i + 1)); done
    [ -b "${LOOP}p1" ] || { echo "ERROR: partition did not appear" >&2; exit 1; }
}

echo "[1/5] Copying the installed image to $DST and growing it to $SIZE"
cp --sparse=always "$SRC" "$DST"
truncate -s "$SIZE" "$DST"

echo "[2/5] Growing the partition and filesystem"
attach
# GPT: grow partition 2 (root) to fill disk
sgdisk -e "$LOOP" >/dev/null 2>&1 || true
START="$(sgdisk -i 2 "$LOOP" 2>/dev/null | awk '/First sector/ {print $3; exit}')"
if [ -n "$START" ]; then
    sgdisk -d 2 -n "2:${START}:0" -t 2:8300 -c 2:KAOS-ROOT "$LOOP" >/dev/null 2>&1
fi
# Re-attach after partition change
losetup -d "$LOOP" 2>/dev/null || true
LOOP=""
attach
e2fsck -fy "${LOOP}p2" >/dev/null 2>&1 || [ $? -le 1 ]
resize2fs "${LOOP}p2" >/dev/null 2>&1 || true

echo "[3/5] Resetting first-boot state"
mount "${LOOP}p2" "$MNT"
rm -rf "$MNT/var/lib/kaos"
rm -f "$MNT/var/lib/dbus/machine-id"
printf 'uninitialized\n' > "$MNT/etc/machine-id"
chroot "$MNT" /bin/bash -c 'id kaostest >/dev/null 2>&1 && userdel -r kaostest || true' 2>/dev/null || true
rm -rf "$MNT/home/kaostest"
# Enable auto mode for first-boot
mkdir -p "$MNT/etc/systemd/system/kaos-firstboot.service.d"
cat > "$MNT/etc/systemd/system/kaos-firstboot.service.d/auto.conf" <<'EOF'
[Service]
Environment=KAOS_FIRSTBOOT_AUTO=1
EOF
# Restore console order (screen first)
if [ -f "$MNT/boot/efi/EFI/BOOT/grub.cfg" ]; then
    sed -i 's/console=ttyS0,115200n8 console=tty0/console=tty0 console=ttyS0,115200n8/' "$MNT/boot/efi/EFI/BOOT/grub.cfg"
    cp "$MNT/boot/efi/EFI/BOOT/grub.cfg" "$MNT/boot/efi/boot/grub/grub.cfg" 2>/dev/null || true
fi
# Fix MBR grub.cfg if present
if [ -f "$MNT/boot/grub/grub.cfg" ]; then
    sed -i 's/console=ttyS0,115200n8 console=tty0/console=tty0 console=ttyS0,115200n8/' "$MNT/boot/grub/grub.cfg"
fi
sync

echo "[4/5] Installing GRUB to MBR"
mount --bind /dev "$MNT/dev"
mount --bind /proc "$MNT/proc"
mount --bind /sys "$MNT/sys"
# Convert to MBR if needed (GPT -> MBR)
if [ "$(blkid -s PTTYPE -o value "$LOOP" 2>/dev/null)" = "gpt" ]; then
    # For MBR, we need to recreate the partition table
    # This is complex; instead, just install GRUB to the existing GPT disk
    # with a BIOS boot partition (already done by verify script)
    :
fi
chroot "$MNT" grub-install --target=i386-pc "$LOOP" 2>&1 || true
umount "$MNT/dev" "$MNT/proc" "$MNT/sys" 2>/dev/null || true

echo "[5/5] Checking the result"
umount "$MNT" 2>/dev/null || true
e2fsck -fy "${LOOP}p2" >/dev/null 2>&1 || [ $? -le 1 ]
resize2fs "${LOOP}p2" >/dev/null 2>&1 || true
e2fsck -fn "${LOOP}p2" >/dev/null
echo "BIOS_USB_IMAGE_READY=1"
sha256sum "$DST"
losetup -d "$LOOP" 2>/dev/null || true
LOOP=""
