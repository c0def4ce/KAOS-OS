#!/usr/bin/env bash
# Prepare a KAOS live root with Calamares installer for native ISO.
# Usage: prepare-calamares-root.sh <prepared-live-root-dir>
set -euo pipefail

usage() {
    cat <<EOF
Usage: $(basename "$0") <prepared-live-root-dir>

Adds Calamares and its KAOS settings to a root prepared by prepare-live-root.sh.
Packages are installed from the root's configured signed Ubuntu repositories.
The root is modified in place; the installer starts only when launched by user.
EOF
}

die() { echo "ERROR: $*" >&2; exit 1; }

ROOT="${1:-}"
[[ -n "$ROOT" && -d "$ROOT" ]] || { usage; die "prepared root directory is required"; }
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
# Install packages from the root's configured signed Ubuntu repositories.
apt-get update -qq
apt-get install -y -qq --no-install-recommends calamares calamares-settings-ubuntu-common calamares-settings-ubuntu-common-data libxcb-cursor0 pkexec squashfs-tools grub-pc-bin grub-efi-amd64 shim-signed efibootmgr
CHROOT

sudo chroot "$ROOT" env QT_QPA_PLATFORM=offscreen /usr/bin/calamares --version >/dev/null

# Add an explicit launcher; never start the destructive installer at boot.
sudo install -d -m 0755 "$ROOT/usr/share/applications"
sudo install -m 0644 "$CONFIG_DIR/kaos-installer.desktop" \
    "$ROOT/usr/share/applications/kaos-installer.desktop"
sudo sed -i 's/\r$//' "$ROOT/usr/share/applications/kaos-installer.desktop"
sudo install -m 0755 "$CONFIG_DIR/kaos-installer" \
    "$ROOT/usr/local/sbin/kaos-installer"
sudo install -d -m 0755 "$ROOT/usr/local/libexec/kaos-installer"
sudo install -m 0644 "$CONFIG_DIR/find-live-squashfs.py" \
    "$ROOT/usr/local/libexec/kaos-installer/find-live-squashfs.py"

# Install Calamares configuration
sudo install -d -m 0755 "$ROOT/etc/calamares"
sudo install -m 0644 "$CONFIG_DIR/settings.conf" "$ROOT/etc/calamares/settings.conf"
sudo install -d -m 0755 "$ROOT/etc/calamares/modules"
for conf in "$CONFIG_DIR"/modules/*.conf; do
    sudo install -m 0644 "$conf" "$ROOT/etc/calamares/modules/$(basename "$conf")"
done
CALAMARES_MODULE_DIR="$ROOT/usr/lib/x86_64-linux-gnu/calamares/modules/kaos-root-check"
sudo install -d -m 0755 "$CALAMARES_MODULE_DIR"
sudo install -m 0644 "$CONFIG_DIR/modules/kaos-root-check/main.py" \
    "$CALAMARES_MODULE_DIR/main.py"
sudo install -m 0644 "$CONFIG_DIR/modules/kaos-root-check/module.desc" \
    "$CALAMARES_MODULE_DIR/module.desc"
LAYOUT_MODULE_DIR="$ROOT/usr/lib/x86_64-linux-gnu/calamares/modules/kaos-layout-check"
sudo install -d -m 0755 "$LAYOUT_MODULE_DIR"
sudo install -m 0644 "$CONFIG_DIR/modules/kaos-layout-check/main.py" \
    "$LAYOUT_MODULE_DIR/main.py"
sudo install -m 0644 "$CONFIG_DIR/modules/kaos-layout-check/module.desc" \
    "$LAYOUT_MODULE_DIR/module.desc"
[[ -x "$ROOT/usr/bin/calamares" ]] || die "Calamares executable was not installed"
[[ -x "$ROOT/usr/bin/pkexec" ]] || die "pkexec was not installed"
sudo chroot "$ROOT" dpkg-query -W -f='${db:Status-Status}\n' libxcb-cursor0 | grep -qx installed \
    || die "Qt XCB cursor dependency was not installed"
grep -qx 'Exec=pkexec /usr/local/sbin/kaos-installer' "$ROOT/usr/share/applications/kaos-installer.desktop" \
    || die "installer launcher does not use pkexec"
[[ -x "$ROOT/usr/local/sbin/kaos-installer" ]] || die "installer preflight launcher was not installed"
[[ -f "$ROOT/usr/local/libexec/kaos-installer/find-live-squashfs.py" ]] || die "live-media resolver was not installed"
[[ -f "$CALAMARES_MODULE_DIR/main.py" ]] || die "root mount preflight module was not installed"
[[ -f "$LAYOUT_MODULE_DIR/main.py" ]] || die "installation layout preflight module was not installed"

# Install branding
sudo install -d -m 0755 "$ROOT/usr/share/calamares/branding/kaos"
sudo install -m 0644 "$ROOT/usr/share/calamares/branding/default/squid.png" \
    "$ROOT/usr/share/calamares/branding/kaos/squid.png"
sudo install -m 0644 "$ROOT/usr/share/calamares/branding/default/languages.png" \
    "$ROOT/usr/share/calamares/branding/kaos/languages.png"
sudo install -m 0644 "$CONFIG_DIR/branding.desc" \
    "$ROOT/usr/share/calamares/branding/kaos/branding.desc"

echo 'CALAMARES_ROOT_READY=1'
echo "CALAMARES_SETTINGS=$ROOT/etc/calamares/settings.conf"