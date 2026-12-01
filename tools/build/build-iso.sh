#!/usr/bin/env bash
# KAOS PoC: build a data/live ISO with UDF support for large model files.
# Usage: build-iso.sh <staging-dir> [output.iso]
set -euo pipefail

usage() {
    cat <<EOF
Usage: $(basename "$0") <staging-dir> [output.iso]

Builds an ISO from a prepared KAOS staging tree using xorriso. UDF is enabled
whenever a file exceeds 4 GiB, so a bundled GGUF model does not hit the ISO9660
single-file limit.

El Torito boot images are used when an isolinux/isolinux.bin, a
boot/grub/i386-pc/eltorito.img, or a FAT boot/efi.img exists in the staging
tree. Without one of those, the result is a data ISO and is explicitly labelled
as non-bootable. When available, /usr/lib/ISOLINUX/isohdpfx.bin is included
for legacy-BIOS USB boot; override its path with KAOS_ISO_HYBRID_MBR.
Other boot paths can be overridden with KAOS_ISO_BOOT_IMAGE,
KAOS_ISO_BOOT_CATALOG and KAOS_ISO_EFI_IMAGE.
EOF
}

die() { echo "ERROR: $*" >&2; exit 1; }

STAGING="${1:-}"
OUT="${2:-kaos-26.04.1.iso}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LICENCE_GATE="$SCRIPT_DIR/../ci/model_licence_gate.py"

[[ -n "$STAGING" && -d "$STAGING" ]] || { usage; die "staging directory is required"; }
command -v xorriso >/dev/null 2>&1 || die "missing required tool: xorriso"
command -v find >/dev/null 2>&1 || die "missing required tool: find"
command -v python3 >/dev/null 2>&1 || die "missing required tool: python3"
[[ -f "$LICENCE_GATE" ]] || die "missing ADR-0002 helper: $LICENCE_GATE"

echo "[1/4] Applying ADR-0002 model licence gate"
if ! python3 "$LICENCE_GATE" "$STAGING" >/dev/null; then
    [[ -f "$STAGING/etc/kaos/model-licence-review" ]] || \
        die "model weights found without etc/kaos/model-licence-review (ADR-0002)"
fi

echo "[2/4] Checking for files larger than the ISO9660 4 GiB limit"
LARGE_FILE="$(find "$STAGING" -type f -size +4G -print -quit || true)"
UDF_FLAG=""
if [[ -n "$LARGE_FILE" ]]; then
    echo "      Large file detected: $LARGE_FILE"
    echo "      Enabling UDF so the file can be stored intact."
    UDF_FLAG="-udf"
else
    echo "      No file exceeds 4 GiB."
fi

BOOT_ARGS=()
BOOT_IMAGE="${KAOS_ISO_BOOT_IMAGE:-}"
BOOT_CATALOG="${KAOS_ISO_BOOT_CATALOG:-}"
EFI_IMAGE="${KAOS_ISO_EFI_IMAGE:-}"
HYBRID_MBR="${KAOS_ISO_HYBRID_MBR:-}"
if [[ -z "$HYBRID_MBR" && -f /usr/lib/ISOLINUX/isohdpfx.bin ]]; then
    HYBRID_MBR="/usr/lib/ISOLINUX/isohdpfx.bin"
fi

if [[ -z "$BOOT_IMAGE" && -f "$STAGING/boot/grub/i386-pc/eltorito.img" ]]; then
    BOOT_IMAGE="boot/grub/i386-pc/eltorito.img"
fi
if [[ -z "$BOOT_IMAGE" && -f "$STAGING/isolinux/isolinux.bin" ]]; then
    BOOT_IMAGE="isolinux/isolinux.bin"
fi
if [[ -z "$BOOT_CATALOG" && "$BOOT_IMAGE" == isolinux/* ]]; then
    BOOT_CATALOG="isolinux/boot.cat"
fi
if [[ -z "$BOOT_CATALOG" && "$BOOT_IMAGE" == boot/grub/* ]]; then
    BOOT_CATALOG="boot/boot.cat"
fi
if [[ -z "$BOOT_CATALOG" && -f "$STAGING/boot/boot.cat" ]]; then
    BOOT_CATALOG="boot/boot.cat"
fi
if [[ -z "$EFI_IMAGE" && -f "$STAGING/boot/efi.img" ]]; then
    EFI_IMAGE="boot/efi.img"
fi

if [[ -n "$BOOT_IMAGE" ]]; then
    [[ -n "$BOOT_CATALOG" ]] || die "El Torito boot image needs KAOS_ISO_BOOT_CATALOG"
    BOOT_ARGS+=(-b "$BOOT_IMAGE" -c "$BOOT_CATALOG" -no-emul-boot -boot-load-size 4 -boot-info-table)
    echo "      BIOS El Torito image: $BOOT_IMAGE"
    if [[ -n "$HYBRID_MBR" ]]; then
        [[ -f "$HYBRID_MBR" ]] || die "hybrid MBR not found: $HYBRID_MBR"
        BOOT_ARGS+=(-isohybrid-mbr "$HYBRID_MBR")
        echo "      Legacy BIOS USB MBR: $HYBRID_MBR"
    else
        echo "      WARNING: no hybrid MBR detected; raw USB boot may fail in legacy BIOS."
    fi
else
    echo "      No BIOS El Torito image detected."
fi
if [[ -n "$EFI_IMAGE" ]]; then
    BOOT_ARGS+=(-eltorito-alt-boot -e "$EFI_IMAGE" -no-emul-boot -isohybrid-gpt-basdat)
    echo "      EFI El Torito image: $EFI_IMAGE"
fi
if [[ ${#BOOT_ARGS[@]} -eq 0 ]]; then
    echo "      WARNING: no boot image detected; output is a data ISO, not bootable."
fi

echo "[3/4] Building ISO"
xorriso -as mkisofs \
    -iso-level 3 \
    $UDF_FLAG \
    "${BOOT_ARGS[@]}" \
    -volid KAOS_26041 \
    -output "$OUT" \
    -rock \
    -joliet \
    "$STAGING"

echo "[4/4] Done"
echo "Built: $OUT"
echo "Verify with: sha256sum $OUT"
