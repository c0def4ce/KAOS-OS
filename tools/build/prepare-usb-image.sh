#!/usr/bin/env bash
# Prepare a verified installed KAOS disk image for a USB drive.
#
# Copies an installed image produced by verify-native-install.sh (KAOS_INSTALL_PROFILE=installed)
# and makes it a fresh install for real hardware:
#   - removes the test first-boot user and marker, so the first real boot asks for identity;
#   - restores the standard kernel console order (screen last), since the test image
#     sends the console to the serial port;
#   - grows the GPT root partition and its ext4 filesystem to fill the target size.
#
# Usage: prepare-usb-image.sh <installed.raw> <out.raw> [size, default 28G]
set -euo pipefail

usage() {
    cat <<EOF
Usage: $(basename "$0") <installed.raw> <out.raw> [size]

Writes <out.raw> as a sparse copy of <installed.raw>, grown to [size] (default 28G).
Must run as root (loop devices, mounts). Does not touch any physical disk.
EOF
}

SRC="${1:-}"
DST="${2:-}"
SIZE="${3:-28G}"
[[ -n "$SRC" && -f "$SRC" && -n "$DST" ]] || { usage; exit 2; }
[[ "$(id -u)" -eq 0 ]] || { echo "ERROR: run as root" >&2; exit 2; }
for tool in sgdisk losetup e2fsck resize2fs mount chroot sha256sum; do
    command -v "$tool" >/dev/null 2>&1 || { echo "ERROR: missing $tool" >&2; exit 2; }
done

MNT="$(mktemp -d /tmp/kaos-usb-root.XXXX)"
LOOP=""
detach() {
    mountpoint -q "$MNT/boot/efi" && umount "$MNT/boot/efi" || true
    mountpoint -q "$MNT" && umount "$MNT" || true
    [ -n "$LOOP" ] && losetup -d "$LOOP" 2>/dev/null || true
    rmdir "$MNT" 2>/dev/null || true
}
trap detach EXIT

attach() {
    LOOP="$(losetup --find --show --partscan "$DST")"
    local i=0
    while [ ! -b "${LOOP}p2" ] && [ "$i" -lt 20 ]; do sleep 0.5; i=$((i + 1)); done
    [ -b "${LOOP}p2" ] || { echo "ERROR: partitions did not appear" >&2; exit 1; }
}

echo "[1/5] Copying the installed image to $DST and growing it to $SIZE"
cp --sparse=always "$SRC" "$DST"
truncate -s "$SIZE" "$DST"

echo "[2/5] Growing the GPT root partition"
attach
sgdisk -e "$LOOP" >/dev/null
START="$(sgdisk -i 2 "$LOOP" | awk '/First sector/ {print $3; exit}')"
sgdisk -d 2 -n "2:${START}:0" -t 2:8300 -c 2:KAOS-ROOT "$LOOP" >/dev/null
losetup -d "$LOOP"
LOOP=""
attach
sgdisk -v "$LOOP" | tail -1

echo "[3/5] Growing the ext4 filesystem"
e2fsck -fy "${LOOP}p2" >/dev/null || [ $? -le 1 ]
resize2fs "${LOOP}p2" >/dev/null

echo "[4/5] Resetting first-boot state and restoring the console order"
mount "${LOOP}p2" "$MNT"
mount "${LOOP}p1" "$MNT/boot/efi"
rm -rf "$MNT/var/lib/kaos"
rm -f "$MNT/var/lib/dbus/machine-id"
printf 'uninitialized\n' > "$MNT/etc/machine-id"
chroot "$MNT" /bin/bash -c 'id kaostest >/dev/null 2>&1 && userdel -r kaostest || true'
rm -rf "$MNT/home/kaostest"
# Test images run non-interactively: auto-create the kaos/kaos account.
mkdir -p "$MNT/etc/systemd/system/kaos-firstboot.service.d"
cat > "$MNT/etc/systemd/system/kaos-firstboot.service.d/auto.conf" <<'EOF'
[Service]
Environment=KAOS_FIRSTBOOT_AUTO=1
EOF
for cfg in "$MNT/boot/efi/EFI/BOOT/grub.cfg" "$MNT/boot/efi/boot/grub/grub.cfg"; do
    [ -f "$cfg" ] && sed -i 's/console=ttyS0,115200n8 console=tty0/console=tty0 console=ttyS0,115200n8/' "$cfg"
done
if grep -q 'console=ttyS0,115200n8 console=tty0' "$MNT/boot/efi/EFI/BOOT/grub.cfg"; then
    echo "ERROR: console order was not restored" >&2
    exit 1
fi
sync

echo "[5/5] Checking the result"
umount "$MNT/boot/efi"
umount "$MNT"
e2fsck -fn "${LOOP}p2" >/dev/null
echo "USB_IMAGE_READY=1"
sha256sum "$DST"
