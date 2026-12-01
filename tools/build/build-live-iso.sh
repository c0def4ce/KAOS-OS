#!/usr/bin/env bash
# Assemble a bootable KAOS live ISO from a prepared rootfs.
# Usage: build-live-iso.sh <root-dir> <output.iso> [stage-dir]
set -euo pipefail

usage() {
    cat <<EOF
Usage: $(basename "$0") <root-dir> <output.iso> [stage-dir]

Builds an ISO with isolinux BIOS boot, a signed shim/GRUB EFI image, a generic
kernel/initrd and an xz-compressed squashfs of the prepared rootfs. The rootfs
must come from tools/build/prepare-live-root.sh. By default, the ISO is an
interactive live image. Set KAOS_LIVE_TEST_MODE=1 to include the test-only
report service, which powers the guest off after reporting a successful boot.
EOF
}

die() { echo "ERROR: $*" >&2; exit 1; }

ROOT_DIR="${1:-}"
OUT="${2:-}"
STAGE="${3:-/tmp/kaos-live-iso}"

[[ -n "$ROOT_DIR" && -d "$ROOT_DIR" ]] || { usage; die "prepared root directory is required"; }
[[ -n "$OUT" ]] || { usage; die "output ISO path is required"; }
LIVE_TEST_MODE="${KAOS_LIVE_TEST_MODE:-0}"
LIVE_TEST_EXCLUDES=()
case "$LIVE_TEST_MODE" in
    0)
        LIVE_TEST_EXCLUDES=(
            -e etc/systemd/system/multi-user.target.wants/kaos-live-report.service
            -e etc/systemd/system/kaos-live-report.service
            -e usr/local/bin/kaos-live-report
        )
        ;;
    1) ;;
    *) die "KAOS_LIVE_TEST_MODE must be 0 or 1" ;;
esac
for tool in sudo cp install find sort xorriso mksquashfs mkfs.fat mmd mcopy truncate sha256sum; do
    command -v "$tool" >/dev/null 2>&1 || die "missing required tool: $tool"
done
[[ -x "$ROOT_DIR/usr/bin/kaos-session" ]] || die "kaos-session is missing from rootfs"
[[ -f /usr/lib/ISOLINUX/isolinux.bin ]] || die "isolinux.bin is missing"
[[ -f /usr/lib/shim/shimx64.efi.signed ]] || die "signed shim is missing"
[[ -f /usr/lib/grub/x86_64-efi-signed/grubx64.efi.signed ]] || die "signed GRUB is missing"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
KERNEL="$(find "$ROOT_DIR/boot" -maxdepth 1 -type f -name 'vmlinuz-*' | sort -V | tail -1)"
INITRD="$(find "$ROOT_DIR/boot" -maxdepth 1 -type f -name 'initrd.img-*' | sort -V | tail -1)"
[[ -n "$KERNEL" && -f "$KERNEL" ]] || die "no generic kernel found"
[[ -n "$INITRD" && -f "$INITRD" ]] || die "no initrd found"

BOOT_PARAMS='boot=live components username=kaos hostname=kaos console=ttyS0,115200n8 console=tty0 ---'
ISO_DIR="$STAGE/iso"

echo '[1/6] Preparing ISO tree'
sudo rm -rf "$STAGE"
sudo install -d -m 0755 "$ISO_DIR/live" "$ISO_DIR/isolinux" "$ISO_DIR/boot/grub"
sudo cp "$KERNEL" "$ISO_DIR/live/vmlinuz"
sudo cp "$INITRD" "$ISO_DIR/live/initrd.img"

echo '[2/6] Creating squashfs'
if [[ "$LIVE_TEST_MODE" == 1 ]]; then
    echo '      Test mode: retaining the boot reporter and its shutdown.'
else
    echo '      Interactive mode: omitting the test boot reporter.'
fi
sudo mksquashfs "$ROOT_DIR" "$ISO_DIR/live/filesystem.squashfs" \
    -noappend -comp xz -no-progress -quiet \
    -e boot -e var/cache/apt/archives -e usr/lib/debug -e tmp -e run \
    "${LIVE_TEST_EXCLUDES[@]}" 1>/dev/null

echo '[3/6] Writing bootloader configuration'
sudo tee "$ISO_DIR/isolinux/isolinux.cfg" >/dev/null <<EOF
DEFAULT kaos
PROMPT 0
TIMEOUT 30
LABEL kaos
  MENU LABEL KAOS PoC live
  KERNEL /live/vmlinuz
  INITRD /live/initrd.img
  APPEND $BOOT_PARAMS
EOF
sudo cp /usr/lib/ISOLINUX/isolinux.bin "$ISO_DIR/isolinux/isolinux.bin"
sudo cp /usr/lib/syslinux/modules/bios/*.c32 "$ISO_DIR/isolinux/" 2>/dev/null || true
sudo tee "$ISO_DIR/boot/grub/grub.cfg" >/dev/null <<EOF
set timeout=10
set default=0
menuentry "KAOS PoC live" {
    linux /live/vmlinuz $BOOT_PARAMS
    initrd /live/initrd.img
}
EOF

echo '[4/6] Creating signed EFI boot image'
EFI_IMG="$ISO_DIR/boot/efi.img"
sudo truncate -s 16M "$EFI_IMG"
sudo mkfs.fat -F12 "$EFI_IMG" >/dev/null
sudo mmd -i "$EFI_IMG" ::/EFI >/dev/null 2>&1 || true
sudo mmd -i "$EFI_IMG" ::/EFI/BOOT >/dev/null 2>&1 || true
sudo mmd -i "$EFI_IMG" ::/boot >/dev/null 2>&1 || true
sudo mmd -i "$EFI_IMG" ::/boot/grub >/dev/null 2>&1 || true
sudo mcopy -i "$EFI_IMG" /usr/lib/shim/shimx64.efi.signed ::/EFI/BOOT/bootx64.efi
sudo mcopy -i "$EFI_IMG" /usr/lib/grub/x86_64-efi-signed/grubx64.efi.signed ::/EFI/BOOT/grubx64.efi
sudo mcopy -i "$EFI_IMG" /usr/lib/shim/mmx64.efi ::/EFI/BOOT/mmx64.efi
sudo mcopy -i "$EFI_IMG" /usr/lib/shim/fbx64.efi ::/EFI/BOOT/fbx64.efi
sudo mcopy -i "$EFI_IMG" "$ISO_DIR/boot/grub/grub.cfg" ::/EFI/BOOT/grub.cfg
sudo mcopy -i "$EFI_IMG" "$ISO_DIR/boot/grub/grub.cfg" ::/boot/grub/grub.cfg

echo '[5/6] Building ISO with build-iso.sh'
"$SCRIPT_DIR/build-iso.sh" "$ISO_DIR" "$OUT"

echo '[6/6] Verifying boot records and checksum'
xorriso -indev "$OUT" -report_el_torito as_mkisofs 2>/dev/null | sed -n '1,20p'
sha256sum "$OUT"
echo 'LIVE_ISO_READY=1'
