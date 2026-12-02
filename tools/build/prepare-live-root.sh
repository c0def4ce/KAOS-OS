#!/usr/bin/env bash
# Prepare an Ubuntu 26.04.1 rootfs for the KAOS live ISO.
# Usage: prepare-live-root.sh <wsl-image> <desktop-repo-dir> <root-dir>
# desktop-repo-dir must contain debs/ and repo/ from tools/desktop/build-desktop.sh.
set -euo pipefail

usage() {
    cat <<EOF
Usage: $(basename "$0") <wsl-image> <desktop-repo-dir> <root-dir>

Extracts the pinned WSL image, installs KAOS desktop packages from the local
signed apt repository, installs a generic kernel with live-boot and X11, then
configures a kaos user with serial and virtual-terminal autologin.

Environment overrides:
  KAOS_DESKTOP_VERSION  package version to install (default: 0.1.3)
EOF
}

die() { echo "ERROR: $*" >&2; exit 1; }

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

WSL_IMAGE="${1:-}"
REPO_DIR="${2:-}"
ROOT_DIR="${3:-}"
VERSION="${KAOS_DESKTOP_VERSION:-0.1.3}"

[[ -n "$WSL_IMAGE" && -f "$WSL_IMAGE" ]] || { usage; die "WSL image is required"; }
[[ -n "$REPO_DIR" && -d "$REPO_DIR/repo" ]] || { usage; die "signed repo directory is required"; }
[[ -n "$ROOT_DIR" ]] || { usage; die "root directory is required"; }
for tool in sudo tar cp install mount umount chroot dpkg-deb python3; do
    command -v "$tool" >/dev/null 2>&1 || die "missing required tool: $tool"
done

ROOT_DIR="$(cd "$(dirname "$ROOT_DIR")" && pwd)/$(basename "$ROOT_DIR")"
REPO_DIR="$(cd "$REPO_DIR" && pwd)"

cleanup() {
    sudo umount -l "$ROOT_DIR/dev/pts" 2>/dev/null || true
    sudo umount -l "$ROOT_DIR/dev" 2>/dev/null || true
    sudo umount -l "$ROOT_DIR/proc" 2>/dev/null || true
    sudo umount -l "$ROOT_DIR/sys" 2>/dev/null || true
}
trap cleanup EXIT

echo "[1/7] Extracting $WSL_IMAGE into $ROOT_DIR"
sudo rm -rf "$ROOT_DIR"
sudo mkdir -p "$ROOT_DIR/dev/pts" "$ROOT_DIR/proc" "$ROOT_DIR/sys"
sudo tar --numeric-owner -xzf "$WSL_IMAGE" -C "$ROOT_DIR"

echo '[2/7] Installing the signed KAOS repository into the rootfs'
sudo rm -rf "$ROOT_DIR/opt/kaos/repo"
sudo mkdir -p "$ROOT_DIR/opt/kaos/repo"
sudo cp -a "$REPO_DIR/repo/." "$ROOT_DIR/opt/kaos/repo/"
sudo install -d -m 0755 "$ROOT_DIR/etc/apt/keyrings"
sudo cp "$REPO_DIR/repo/kaos-archive-keyring.gpg" \
    "$ROOT_DIR/etc/apt/keyrings/kaos-desktop.gpg"
sudo tee "$ROOT_DIR/etc/apt/sources.list.d/kaos-desktop.list" >/dev/null <<'EOF'
deb [signed-by=/etc/apt/keyrings/kaos-desktop.gpg] file:/opt/kaos/repo resolute main
EOF
sudo rm -f "$ROOT_DIR/etc/apt/sources.list.d/kaos-desktop.sources"
sudo cp /etc/resolv.conf "$ROOT_DIR/etc/resolv.conf"

echo '[3/7] Entering the rootfs and refreshing apt'
sudo mount --bind /dev "$ROOT_DIR/dev"
sudo mount --bind /dev/pts "$ROOT_DIR/dev/pts"
sudo mount -t proc proc "$ROOT_DIR/proc"
sudo mount -t sysfs sys "$ROOT_DIR/sys"
sudo chroot "$ROOT_DIR" /bin/bash -c '
set -e
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get -f install -y -qq || true
'

echo '[4/7] Recording the shared signed package baseline'
sudo python3 "$REPO_ROOT/tools/packaging/common_baseline.py" \
    --adapter native \
    --manifest-copy "$ROOT_DIR/etc/kaos/common-baseline.json" \
    --upstream-list "$ROOT_DIR/etc/kaos/common-baseline-upstream.txt" \
    --kaos-list "$ROOT_DIR/etc/kaos/common-baseline-kaos.txt"

echo "[5/7] Installing the common baseline and signed KAOS packages ($VERSION)"
sudo env KAOS_DESKTOP_VERSION="$VERSION" chroot "$ROOT_DIR" /bin/bash -c '
set -e
export DEBIAN_FRONTEND=noninteractive
mapfile -t COMMON_UPSTREAM < /etc/kaos/common-baseline-upstream.txt
if (( ${#COMMON_UPSTREAM[@]} > 0 )); then
    apt-get install -y -qq --no-install-recommends "${COMMON_UPSTREAM[@]}"
fi
mapfile -t KAOS_PACKAGES < /etc/kaos/common-baseline-kaos.txt
kaos_args=()
for package in "${KAOS_PACKAGES[@]}"; do
    kaos_args+=("${package}=$KAOS_DESKTOP_VERSION")
done
apt-get install -y -qq --allow-downgrades "${kaos_args[@]}"
'

echo '[6/7] Installing kernel, live-boot and X11'
sudo chroot "$ROOT_DIR" /bin/bash -c '
set -e
export DEBIAN_FRONTEND=noninteractive
apt-get install -y -qq --no-install-recommends \
    linux-image-generic linux-firmware initramfs-tools live-boot live-boot-initramfs-tools \
    xinit xserver-xorg-core xserver-xorg-input-libinput xauth sudo dosfstools \
    grub-efi-amd64
'

echo '[7/7] Configuring the live user and autologin'
sudo chroot "$ROOT_DIR" /bin/bash -c '
set -e
if ! id kaos >/dev/null 2>&1; then
    useradd -m -s /bin/bash kaos
fi
usermod -aG sudo,cdrom,dialout,audio kaos
printf "root:kaos\nkaos:kaos\n" | chpasswd
mkdir -p /etc/systemd/system/getty@tty1.service.d
cat > /etc/systemd/system/getty@tty1.service.d/autologin.conf <<"EOF"
[Service]
ExecStart=
ExecStart=-/sbin/agetty --autologin kaos --noclear %I $TERM
EOF
mkdir -p /etc/systemd/system/serial-getty@ttyS0.service.d
cat > /etc/systemd/system/serial-getty@ttyS0.service.d/autologin.conf <<"EOF"
[Service]
ExecStart=
ExecStart=-/sbin/agetty --autologin kaos -s --keep-baud 115200,57600,38400,9600 %I $TERM
EOF
cat > /etc/skel/.xinitrc <<"EOF"
#!/bin/sh
exec kaos-session
EOF
chmod 0755 /etc/skel/.xinitrc
cp /etc/skel/.xinitrc /home/kaos/.xinitrc
chown kaos:kaos /home/kaos/.xinitrc
cat > /etc/skel/.profile <<"EOF"
# KAOS PoC: start the Qt shell on the first virtual terminal.
if [ -z "${DISPLAY:-}" ] && [ "$(tty)" = "/dev/tty1" ]; then
    exec startx
fi
EOF
cp /etc/skel/.profile /home/kaos/.profile
chown kaos:kaos /home/kaos/.profile
uid="$(id -u kaos)"
mkdir -p "/run/user/$uid"
chown kaos:kaos "/run/user/$uid"
cat > /etc/systemd/system/kaos-live-shell.service <<"EOF"
[Unit]
Description=KAOS PoC shell smoke test (offscreen Qt)

[Service]
Type=simple
User=kaos
Group=kaos
Environment=QT_QPA_PLATFORM=offscreen
Environment=XDG_RUNTIME_DIR=/run/user/1000
ExecStart=/usr/bin/kaos-session

[Install]
WantedBy=multi-user.target
EOF
systemctl enable kaos-live-shell.service
cat > /usr/local/bin/kaos-live-report <<"EOF"
#!/bin/sh
sleep 12
{
    echo "KAOS_LIVE_BOOT=1"
    date -u +"UTC=%Y-%m-%dT%H:%M:%SZ"
    uname -r
    pgrep -a kaos-session || echo "KAOS_SESSION_NOT_RUNNING=1"
} > /dev/ttyS0 2>&1
mkdir -p /mnt/kaos-share
if mount -t virtiofs kaosshare /mnt/kaos-share 2>/dev/null; then
    {
        echo "KAOS_LIVE_BOOT=1"
        date -u +"UTC=%Y-%m-%dT%H:%M:%SZ"
        uname -r
        pgrep -a kaos-session || echo "KAOS_SESSION_NOT_RUNNING=1"
    } > /mnt/kaos-share/boot-report.txt 2>&1
fi
poweroff -f
EOF
chmod 0755 /usr/local/bin/kaos-live-report
cat > /etc/systemd/system/kaos-live-report.service <<"EOF"
[Unit]
Description=KAOS PoC live boot report
After=basic.target getty@tty1.service serial-getty@ttyS0.service kaos-live-shell.service
Wants=getty@tty1.service serial-getty@ttyS0.service kaos-live-shell.service

[Service]
Type=oneshot
ExecStart=/usr/local/bin/kaos-live-report

[Install]
WantedBy=multi-user.target
EOF
systemctl enable kaos-live-report.service
'

sudo install -d -m 0755 "$ROOT_DIR/etc/kaos"
sudo install -m 0644 "$REPO_ROOT/tools/build/config/kaos-motd" "$ROOT_DIR/etc/kaos/motd"
sudo test -x "$ROOT_DIR/usr/bin/kaos-session" || die "kaos-session missing"
sudo find "$ROOT_DIR/boot" -maxdepth 1 -type f -name 'vmlinuz-*' -print -quit | grep -q . \
    || die "no generic kernel in staged root"
sudo find "$ROOT_DIR/boot" -maxdepth 1 -type f -name 'initrd.img-*' -print -quit | grep -q . \
    || die "no initrd in staged root"
echo 'LIVE_ROOT_READY=1'
