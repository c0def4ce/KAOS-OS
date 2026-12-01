#!/usr/bin/env bash
# KAOS Phase 0 PoC: build a .wsl distribution package.
# Usage: build-wsl.sh <rootfs.tar.gz> [output.wsl] [manifest.json]
set -euo pipefail

usage() {
    cat <<EOF
Usage: $(basename "$0") <rootfs.tar.gz> [output.wsl] [manifest.json]

Builds a WSL distribution package from an Ubuntu 26.04.1 root filesystem.
Requires tar, gzip, sha256sum, base64, install, find, sort and root-like
ownership preservation (run as root or in a container with numeric owner
support).
EOF
}

die() { echo "ERROR: $*" >&2; exit 1; }

ROOTFS="${1:-}"
OUT="${2:-kaos.wsl}"
MANIFEST="${3:-manifest.json}"

[[ -n "$ROOTFS" && -f "$ROOTFS" ]] || { usage; die "rootfs tarball is required"; }
for tool in tar gzip sha256sum base64 install find sort python3; do
    command -v "$tool" >/dev/null 2>&1 || die "missing required tool: $tool"
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
CONFIG_DIR="$SCRIPT_DIR/config"
ASSETS_DIR="$SCRIPT_DIR/assets"

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

echo "[1/7] Extracting $ROOTFS"
tar -xzf "$ROOTFS" -C "$TMP"

[[ -f "$TMP/etc/os-release" ]] || die "rootfs has no /etc/os-release"
if ! grep -Eq 'VERSION_ID="?26\.04(\.1)?"?' "$TMP/etc/os-release"; then
    die "base must be Ubuntu 26.04.x (ADR-0006); got: $(grep '^VERSION_ID=' "$TMP/etc/os-release" || true)"
fi

echo "[2/7] Applying ADR-0002 model licence gate"
if ! python3 "$REPO_ROOT/tools/ci/model_licence_gate.py" "$TMP"; then
    [[ -f "$TMP/etc/kaos/model-licence-review" ]] || \
        die "model weights found without /etc/kaos/model-licence-review (ADR-0002)"
fi

echo "[3/7] Installing WSL configuration files"
mkdir -p "$TMP/etc/kaos" "$TMP/usr/lib/wsl"
install -m 0644 "$CONFIG_DIR/wsl-distribution.conf" "$TMP/etc/wsl-distribution.conf"
install -m 0644 "$CONFIG_DIR/wsl.conf" "$TMP/etc/wsl.conf"
install -m 0755 "$CONFIG_DIR/kaos-oobe.sh" "$TMP/etc/kaos/oobe.sh"
install -m 0644 "$REPO_ROOT/tools/build/config/kaos-motd" "$TMP/etc/kaos/motd"
install -m 0644 "$CONFIG_DIR/kaos-terminal-profile.json" "$TMP/usr/lib/wsl/kaos-terminal-profile.json"
base64 -d "$ASSETS_DIR/kaos.ico.b64" > "$TMP/usr/lib/wsl/kaos.ico"

ICON_SIZE="$(stat -c '%s' "$TMP/usr/lib/wsl/kaos.ico")"
(( ICON_SIZE <= 10485760 )) || die "icon exceeds 10 MB WSL limit"

echo "[4/7] Recording the shared signed package baseline"
python3 "$REPO_ROOT/tools/packaging/common_baseline.py" \
    --adapter wsl \
    --manifest-copy "$TMP/etc/kaos/common-baseline.json" \
    --upstream-list "$TMP/etc/kaos/common-baseline-upstream.txt" \
    --kaos-list "$TMP/etc/kaos/common-baseline-kaos.txt"

echo "[5/7] Removing files WSL forbids in the rootfs"
rm -f "$TMP/etc/resolv.conf"
if [[ -f "$TMP/etc/shadow" ]] && grep -Eq '^[^:]+:[^!*]' "$TMP/etc/shadow"; then
    die "password hashes found in /etc/shadow; remove them before packaging"
fi

echo "[6/7] Creating gzip tar and renaming to .wsl"
(
    cd "$TMP"
    find . -mindepth 1 -printf '%P\0' | sort -z |
        tar --null --numeric-owner --no-recursion -cf - -T -
) | gzip --best > "${OUT}.tmp"
mv "${OUT}.tmp" "$OUT"

echo "[7/7] Writing distribution manifest"
HASH="$(sha256sum "$OUT" | awk '{print $1}')"
cat > "$MANIFEST" <<EOF
{
  "ModernDistributions": {
    "kaos": [
      {
        "Name": "kaos-26.04",
        "FriendlyName": "KAOS 26.04 LTS (Resolute Raccoon)",
        "Default": true,
        "Amd64Url": {
          "Url": "https://example.invalid/kaos.wsl",
          "Sha256": "$HASH"
        }
      }
    ]
  }
}
EOF

echo "Built: $OUT"
echo "Manifest: $MANIFEST"
echo "SHA256: $HASH"
echo "Install with: wsl --install --from-file $OUT"
