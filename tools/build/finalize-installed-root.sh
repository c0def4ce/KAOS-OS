#!/usr/bin/env bash
# Turn a copied KAOS live root into an installed-system root (ADR-0003).
#
# Removes everything that exists only for the live test image: tty autologin,
# the live boot report that powers the machine off, the default kaos account and
# the default root password. Clears the machine ID so the upstream
# systemd-firstboot prompts run, installs ufw and unattended-upgrades, and adds
# the KAOS first-boot unit. The root directory must be a copy of the prepared
# root that this script may modify.
#
# Usage: finalize-installed-root.sh <root-dir>
set -euo pipefail

usage() {
    cat <<EOF
Usage: $(basename "$0") <root-dir>

Modifies the copied root in place. Bind-mounts /dev, /proc and /sys for the
apt step when they are not already mounted, and unmounts them on exit.
EOF
}

die() { echo "ERROR: $*" >&2; exit 1; }

ROOT="${1:-}"
[[ -n "$ROOT" && -d "$ROOT" ]] || { usage; die "root directory is required"; }
[[ -x "$ROOT/usr/bin/kaos-session" ]] || die "root is not a prepared KAOS root"
REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
FIRSTBOOT_SCRIPT="$REPO_ROOT/tools/firstboot/kaos-firstboot.sh"
FIRSTBOOT_UNIT="$REPO_ROOT/tools/firstboot/kaos-firstboot.service"
[[ -f "$FIRSTBOOT_SCRIPT" && -f "$FIRSTBOOT_UNIT" ]] || die "first-boot sources are missing"

MOUNTED=()
cleanup() {
    for target in "${MOUNTED[@]:-}"; do
        [ -n "$target" ] && sudo umount -l "$target" 2>/dev/null || true
    done
}
trap cleanup EXIT

bind_once() {
    local source="$1" target="$2"
    if ! mountpoint -q "$target" 2>/dev/null; then
        sudo mount --bind "$source" "$target"
        MOUNTED+=("$target")
    fi
}

echo "[1/6] Removing live-only autologin and boot-report units"
sudo rm -f \
    "$ROOT/etc/systemd/system/getty@tty1.service.d/autologin.conf" \
    "$ROOT/etc/systemd/system/serial-getty@ttyS0.service.d/autologin.conf" \
    "$ROOT/etc/systemd/system/kaos-live-shell.service" \
    "$ROOT/etc/systemd/system/kaos-live-report.service" \
    "$ROOT/etc/systemd/system/multi-user.target.wants/kaos-live-shell.service" \
    "$ROOT/etc/systemd/system/multi-user.target.wants/kaos-live-report.service" \
    "$ROOT/usr/local/bin/kaos-live-report"
sudo rmdir "$ROOT/etc/systemd/system/getty@tty1.service.d" 2>/dev/null || true
sudo rmdir "$ROOT/etc/systemd/system/serial-getty@ttyS0.service.d" 2>/dev/null || true
for unit in getty@tty1.service serial-getty@ttyS0.service; do
    unit_path="$ROOT/etc/systemd/system/$unit"
    if [ -L "$unit_path" ] && [ "$(readlink "$unit_path")" = "/dev/null" ]; then
        sudo rm -f "$unit_path"
    fi
done

if sudo grep -rqs 'NOPASSWD' "$ROOT/etc/sudoers" "$ROOT/etc/sudoers.d" 2>/dev/null; then
    die "a sudoers rule grants NOPASSWD; remove it from the prepared root first"
fi

echo "[2/6] Removing the live account and locking root"
bind_once /dev "$ROOT/dev"
bind_once /proc "$ROOT/proc"
bind_once /sys "$ROOT/sys"
sudo chroot "$ROOT" /bin/bash -c '
set -e
if id kaos >/dev/null 2>&1; then
    userdel -r kaos >/dev/null 2>&1 || userdel kaos
fi
rm -rf /home/kaos
usermod -p "!" root
'

echo "[3/6] Removing live data and clearing the first-boot marker"
sudo rm -rf "$ROOT/var/lib/kaos"
sudo rm -f "$ROOT/var/lib/dbus/machine-id"

echo "[4/6] Installing ufw and automatic security updates"
[ -r /etc/resolv.conf ] || die "host /etc/resolv.conf is needed for the apt step"
sudo rm -f "$ROOT/etc/resolv.conf"
sudo install -m 0644 /etc/resolv.conf "$ROOT/etc/resolv.conf"
sudo chroot "$ROOT" /bin/bash -c '
set -e
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends ufw unattended-upgrades
'

echo "[5/6] Installing the KAOS first-boot unit, script and terminal banner"
sudo install -d -m 0755 "$ROOT/etc/kaos"
sudo install -m 0644 "$REPO_ROOT/tools/build/config/kaos-motd" "$ROOT/etc/kaos/motd"
echo "[6/6] Installing the KAOS first-boot unit and script"
sudo install -D -m 0755 "$FIRSTBOOT_SCRIPT" \
    "$ROOT/usr/lib/kaos/firstboot/kaos-firstboot.sh"
sudo install -D -m 0644 "$FIRSTBOOT_UNIT" \
    "$ROOT/etc/systemd/system/kaos-firstboot.service"
sudo mkdir -p "$ROOT/etc/systemd/system/multi-user.target.wants"
sudo ln -sf /etc/systemd/system/kaos-firstboot.service \
    "$ROOT/etc/systemd/system/multi-user.target.wants/kaos-firstboot.service"

echo "[6/6] Marking the machine ID as uninitialized so systemd-firstboot runs"
# systemd-firstboot runs only when /etc/machine-id is empty or contains the
# special value. Writing the value is more reliable than truncating, because
# some package postinst scripts regenerate an empty file.
printf 'uninitialized\n' | sudo tee "$ROOT/etc/machine-id" >/dev/null
sudo rm -f "$ROOT/var/lib/dbus/machine-id"
sudo rm -rf "$ROOT/var/lib/kaos"
echo 'MACHINE_ID_UNINITIALIZED=1'

echo "[7/7] Checking that no live-only piece remains"
for leftover in \
    "$ROOT/etc/systemd/system/getty@tty1.service.d/autologin.conf" \
    "$ROOT/usr/local/bin/kaos-live-report" \
    "$ROOT/etc/systemd/system/kaos-live-report.service"; do
    [ ! -e "$leftover" ] || die "live-only file remains: ${leftover#"$ROOT"}"
done
sudo chroot "$ROOT" id kaos >/dev/null 2>&1 && die "live account kaos remains" || true
echo 'INSTALLED_ROOT_READY=1'
