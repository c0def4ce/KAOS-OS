#!/usr/bin/env bash
# KAOS Phase 0 PoC: build a native ISO with UDF support for large model files.
# Usage: build-iso.sh <staging-dir> [output.iso]
set -euo pipefail

usage() {
    cat <<EOF
Usage: $(basename "$0") <staging-dir> [output.iso]

Builds an ISO from a prepared KAOS staging tree using xorriso.
UDF is enabled whenever a file exceeds 4 GiB, so a bundled GGUF model does
not hit the ISO9660 single-file limit.
EOF
}

die() { echo "ERROR: $*" >&2; exit 1; }

STAGING="${1:-}"
OUT="${2:-kaos-26.04.1.iso}"

[[ -n "$STAGING" && -d "$STAGING" ]] || { usage; die "staging directory is required"; }
command -v xorriso >/dev/null 2>&1 || die "missing required tool: xorriso"
command -v find >/dev/null 2>&1 || die "missing required tool: find"

echo "[1/4] Applying ADR-0002 model licence gate"
if find "$STAGING" -type f \( -name '*.gguf' -o -name '*.bin' \) -print -quit | grep -q .; then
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

echo "[3/4] Building ISO"
xorriso -as mkisofs \
    -iso-level 3 \
    $UDF_FLAG \
    -volid KAOS_26041 \
    -output "$OUT" \
    -rock \
    -joliet \
    "$STAGING"

echo "[4/4] Done"
echo "Built: $OUT"
echo "Verify with: sha256sum $OUT"
