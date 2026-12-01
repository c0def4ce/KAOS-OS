#!/usr/bin/env bash
# Prepare a KAOS live root with Calamares installer for native ISO.
# Usage: prepare-calamares-root.sh <prepared-live-root-dir> <calamares-repo-dir>
set -euo pipefail

usage() {
    cat <<EOF
Usage: $(basename "$0") <prepared-live-root-dir> <calamares-repo-dir>

Adds Calamares and its KAOS settings to a root prepared by prepare-live-root.sh.
calamares-repo-dir must contain the signed Calamares .deb and settings package.
The root is modified in place.
EOF
}

die() { echo "ERROR: $*" >&2; exit 1; }

ROOT="${1:-}"
REPO="${2:-}"
[[ -n "$ROOT" && -d "$ROOT" ]] || { usage; die "prepared root directory is required"; }
[[ -n "$REPO" && -d "$REPO" ]] || { usage; die "calamares repo directory is required"; }
[[ -x "$ROOT/usr/bin/kaos-session" ]] || die "root is not a prepared KAOS root"
REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
CONFIG_DIR="$REPO_ROOT/tools/build/config/calamares"

for tool in sudo mount chroot cp; do
    command -v "$tool" >/dev/null 2>&1 || die "missing required tool: $tool"
done

cleanup() {
    sudo umount -l "$ROOT/dev/pts" 2>/dev/null || true
    sudo umount -l "$ROOT/dev" 2>/dev/null || true
    sudo umount -l "$ROOT/proc" 2>/dev/null || true
    sudo umount -l "$ROOT/sys" 2>/dev/null || true
}
trap cleanup EXIT

sudo mount --bind /dev "$ROOT/dev"
sudo mount --bind /dev/pts "$ROOT/dev/pts"
sudo mount -t proc proc "$ROOT/proc"
sudo mount -t sysfs sys "$ROOT/sys"
# Network access for apt
sudo rm -f "$ROOT/etc/resolv.conf"
sudo cp /etc/resolv.conf "$ROOT/etc/resolv.conf"

sudo chroot "$ROOT" /bin/bash -s <<CHROOT
set -e
export DEBIAN_FRONTEND=noninteractive
# Install Calamares from the local signed repository
apt-get update -qq
apt-get install -y -qq --no-install-recommends calamares calamares-settings-ubuntu-common calamares-settings-ubuntu-common-data grub-pc grub-efi-amd64 shim-signed
CHROOT

# Install Calamares configuration
sudo install -d -m 0755 "$ROOT/etc/calamares"
sudo install -m 0644 "$CONFIG_DIR/settings.conf" "$ROOT/etc/calamares/settings.conf"
sudo install -d -m 0755 "$ROOT/etc/calamares/modules"
for conf in "$CONFIG_DIR"/modules/*.conf; do
    sudo install -m 0644 "$conf" "$ROOT/etc/calamares/modules/$(basename "$conf")"
done

# Install branding
sudo install -d -m 0755 "$ROOT/usr/share/calamares/branding/kaos"
sudo install -m 0644 "$CONFIG_DIR/branding.desc" \
    "$ROOT/usr/share/calamares/branding/kaos/branding.desc"

echo 'CALAMARES_ROOT_READY=1'
echo "CALAMARES_SETTINGS=$ROOT/etc/calamares/settings.conf"