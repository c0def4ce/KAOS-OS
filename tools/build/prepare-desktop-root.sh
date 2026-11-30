#!/usr/bin/env bash
# Configure a prepared KAOS live root to render kaos-session on Xvfb and capture proof.
# Usage: prepare-desktop-root.sh <root-dir> [capture-delay-seconds]
set -euo pipefail

usage() {
    cat <<EOF
Usage: $(basename "$0") <root-dir> [capture-delay-seconds]

Adds Xvfb, x11-apps and x11-utils to a root prepared by prepare-live-root.sh,
runs the packaged kaos-session through an xcb Qt platform, and installs a oneshot
service that writes a window framebuffer capture to the serial console before
powering off. The capture delay defaults to 90 seconds so TCG boots have time to
map the window. This is a visible Qt window test, not a session-manager test.
EOF
}

die() { echo "ERROR: $*" >&2; exit 1; }

ROOT="${1:-}"
DELAY="${2:-90}"
[[ -n "$ROOT" && -d "$ROOT" ]] || { usage; die "prepared root directory is required"; }
[[ "$DELAY" =~ ^[0-9]+$ ]] || die "capture delay must be an integer number of seconds"
for tool in sudo mount chroot; do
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

sudo chroot "$ROOT" env KAOS_CAPTURE_DELAY="$DELAY" /bin/bash -s <<'CHROOT'
set -e
export DEBIAN_FRONTEND=noninteractive
apt-get install -y -qq --no-install-recommends xvfb x11-apps x11-utils

cat > /etc/systemd/system/kaos-live-shell.service <<EOF
[Unit]
Description=KAOS visible Qt shell on Xvfb

[Service]
Type=simple
User=kaos
Group=kaos
Environment=DISPLAY=:99
Environment=QT_QPA_PLATFORM=xcb
Environment=QT_DEBUG_PLUGINS=1
Environment=XAUTHORITY=/home/kaos/.Xauthority
Environment=XDG_RUNTIME_DIR=/run/user/1000
ExecStart=/bin/sh -c "Xvfb :99 -screen 0 800x600x24 -nolisten tcp 2>/dev/ttyS0 & sleep 3; exec /usr/bin/kaos-session 2>/dev/ttyS0"

[Install]
WantedBy=multi-user.target
EOF

cat > /usr/local/bin/kaos-desktop-capture <<EOF
#!/bin/sh
sleep ${KAOS_CAPTURE_DELAY}
{
  echo "KAOS_DESKT_CAPTURE_BEGIN"
  systemctl status kaos-live-shell.service --no-pager -l 2>&1 | head -25
  pgrep -a kaos-session || echo "KAOS_SESSION_NOT_RUNNING=1"
  pid="\$(pgrep -f /usr/bin/kaos-session | head -1)"
  if [ -n "\$pid" ]; then tr "\\000" "\\n" < /proc/\$pid/environ | grep -Ei 'QT|DISPLAY' || true; fi
  DISPLAY=:99 xdpyinfo | grep -m1 dimensions || echo "KAOS_NO_DISPLAY=1"
  DISPLAY=:99 xwininfo -root -tree | head -12 || true
  wid="\$(DISPLAY=:99 xwininfo -root -tree | grep '"KAOS"' | head -1 | cut -d'"' -f1 | tr -d ' ')"
  echo "KAOS_WINDOW_ID=\${wid:-none}"
  if [ -n "\$wid" ]; then
    DISPLAY=:99 xwd -id "\$wid" -silent | gzip -9 | base64 -w 100
  fi
  echo "KAOS_DESKT_CAPTURE_END"
} > /dev/ttyS0 2>&1
poweroff -f
EOF
chmod 0755 /usr/local/bin/kaos-desktop-capture

cat > /etc/systemd/system/kaos-desktop-capture.service <<EOF
[Unit]
Description=KAOS PoC visible desktop framebuffer capture
After=kaos-live-shell.service
Wants=kaos-live-shell.service

[Service]
Type=oneshot
ExecStart=/usr/local/bin/kaos-desktop-capture

[Install]
WantedBy=multi-user.target
EOF
systemctl enable kaos-live-shell.service
systemctl enable kaos-desktop-capture.service
systemctl disable kaos-live-report.service || true
rm -f /etc/systemd/system/multi-user.target.wants/kaos-live-report.service
CHROOT

echo 'DESKTOP_ROOT_READY=1'
