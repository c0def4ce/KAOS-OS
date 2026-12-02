#!/usr/bin/env bash
# Configure a prepared KAOS live root for Plasma testing or live use.
# Usage: prepare-plasma-root.sh <root-dir> [capture-delay-seconds]
set -euo pipefail

usage() {
    cat <<EOF
Usage: $(basename "$0") <root-dir> [capture-delay-seconds]

Adds unmodified upstream Plasma, KWin X11, SDDM, hardware support and desktop
utilities from the signed Ubuntu archive to a root prepared by
prepare-live-root.sh. The default test mode uses Xvfb and captures the
session to serial. Set KAOS_PLASMA_MODE=live to configure an interactive
physical-display session.
EOF
}

die() { echo "ERROR: $*" >&2; exit 1; }

ROOT="${1:-}"
DELAY="${2:-150}"
MODE="${KAOS_PLASMA_MODE:-test}"
[[ -n "$ROOT" && -d "$ROOT" ]] || { usage; die "prepared root directory is required"; }
[[ "$DELAY" =~ ^[0-9]+$ ]] || die "capture delay must be an integer number of seconds"
[[ "$MODE" == "test" || "$MODE" == "live" ]] || die "KAOS_PLASMA_MODE must be test or live"
for tool in sudo mount chroot; do
    command -v "$tool" >/dev/null 2>&1 || die "missing required tool: $tool"
done
[[ -x "$ROOT/usr/bin/kaos-session" ]] || die "rootfs lacks kaos-session"

sudo mkdir -p "$ROOT/tmp" "$ROOT/run/systemd/resolve"
sudo chmod 1777 "$ROOT/tmp"
if [[ -L "$ROOT/etc/resolv.conf" || ! -s "$ROOT/etc/resolv.conf" ]]; then
    sudo rm -f "$ROOT/etc/resolv.conf"
    sudo cp /etc/resolv.conf "$ROOT/etc/resolv.conf"
fi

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

sudo chroot "$ROOT" env KAOS_CAPTURE_DELAY="$DELAY" KAOS_PLASMA_MODE="$MODE" /bin/bash -s <<'CHROOT'
set -e
export DEBIAN_FRONTEND=noninteractive

# Use the package lists already staged by prepare-live-root.sh. Updating here
# would require gpgv in the minimal live root and is not needed for the pilot.
# Ubuntu's Falkon postinst creates this Qt 5 dictionary link without its parent.
mkdir -p /usr/share/qt5
apt-get install -y -qq --no-install-recommends \
    plasma-desktop plasma-session-x11 kwin-x11 sddm dolphin konsole falkon flameshot vokoscreen-ng \
    systemsettings plasma-nm network-manager wpasupplicant iw rfkill ethtool \
    polkit-kde-agent-1 dbus-x11 \
    pipewire-audio alsa-ucm-conf alsa-utils plasma-pa \
    libgl1-mesa-dri i965-va-driver mesa-utils pciutils kdialog
if [ "$KAOS_PLASMA_MODE" = test ]; then
    apt-get install -y -qq --no-install-recommends xvfb x11-apps x11-utils
    mkdir -p /etc/polkit-1/rules.d
    cat > /etc/polkit-1/rules.d/60-kaos-installer-test.rules <<'EOF'
polkit.addRule(function(action, subject) {
    if (action.id === "org.freedesktop.policykit.exec" &&
        action.lookup("program") === "/usr/local/sbin/kaos-installer" &&
        subject.user === "kaos") {
        return polkit.Result.YES;
    }
});
EOF
fi

# Ubuntu's vendor drop-in marks Ethernet unmanaged; shadow it so NetworkManager
# can configure wired adapters in the live image.
mkdir -p /etc/NetworkManager/conf.d
cat > /etc/NetworkManager/conf.d/10-globally-managed-devices.conf <<'EOF'
[keyfile]
EOF

for binary in /usr/bin/startplasma-x11 /usr/bin/kwin_x11 /usr/bin/sddm \
              /usr/bin/dolphin /usr/bin/konsole /usr/bin/falkon /usr/bin/flameshot \
              /usr/bin/vokoscreenNG /usr/bin/systemsettings; do
    test -x "$binary" || { echo "missing $binary" >&2; exit 1; }
done
test -f /usr/share/xsessions/plasmax11.desktop || { echo "missing plasmax11.desktop" >&2; exit 1; }

if [ "$KAOS_PLASMA_MODE" = test ]; then
test -x /usr/bin/Xvfb || { echo "missing /usr/bin/Xvfb" >&2; exit 1; }

rm -f /etc/sddm.conf.d/kaos-live.conf
# SDDM appends an Xorg-style VT argument that Xvfb rejects. Keep the displayfd
# and auth arguments intact while dropping the bare vtN token.
cat > /usr/local/bin/kaos-xvfb <<'EOF'
#!/bin/bash
filtered=()
for arg in "$@"; do
    case "$arg" in
        vt[0-9]*) ;;
        *) filtered+=("$arg") ;;
    esac
done
exec /usr/bin/Xvfb "${filtered[@]}"
EOF
chmod 0755 /usr/local/bin/kaos-xvfb

mkdir -p /etc/sddm.conf.d
cat > /etc/sddm.conf.d/kaos-pilot.conf <<'EOF'
[Autologin]
User=kaos
Session=plasmax11.desktop
Relogin=false

[General]
DisplayServer=x11
Numlock=none

[X11]
ServerPath=/usr/local/bin/kaos-xvfb
ServerArguments=-screen 0 800x600x24 -nolisten tcp
SessionCommand=/etc/sddm/Xsession
EOF

cat > /usr/local/bin/kaos-plasma-capture <<'EOF'
#!/bin/sh
sleep "${KAOS_CAPTURE_DELAY}"
{
    echo "KAOS_PLASMA_CAPTURE_BEGIN"
    date -u +"UTC=%Y-%m-%dT%H:%M:%SZ"
    uname -r
    for package in plasma-desktop kwin-x11 sddm dolphin konsole falkon flameshot vokoscreen-ng systemsettings plasma-nm network-manager wpasupplicant iw rfkill ethtool polkit-kde-agent-1 pipewire-audio alsa-ucm-conf alsa-utils plasma-pa libgl1-mesa-dri i965-va-driver mesa-utils pciutils kdialog linux-firmware; do
        dpkg-query -W -f='${db:Status-Status}\n' "$package" 2>/dev/null | grep -qx installed || {
            echo "KAOS_MISSING_PACKAGE=${package}"
            exit 1
        }
    done
    echo "KAOS_PLASMA_APPS_READY=1"
    echo "KAOS_HARDWARE_SUPPORT_PACKAGES_READY=1"
    module_root="/lib/modules/$(uname -r)/kernel/drivers/net"
    for module in r8169 rtw88_usb rtl8xxxu; do
        find "$module_root" -type f -name "${module}.ko*" -print -quit | grep -q . || {
            echo "KAOS_MISSING_NETWORK_MODULE=${module}"
            exit 1
        }
    done
    find /lib/firmware/rtw88 -type f -name 'rtw8822c_fw*' -print -quit | grep -q . || {
        echo "KAOS_MISSING_NETWORK_FIRMWARE=rtw88"
        exit 1
    }
    echo "KAOS_REALTEK_SUPPORT_READY=1"
    dpkg-query -W -f='${Package}=${Version}\n' plasma-desktop kwin-x11 sddm dolphin konsole falkon flameshot vokoscreen-ng systemsettings plasma-nm network-manager pipewire-audio plasma-pa i965-va-driver libgl1-mesa-dri linux-firmware
    media_resolver=/usr/local/libexec/kaos-installer/find-live-squashfs.py
    if [ -f "$media_resolver" ]; then
        media_source="$(/usr/bin/python3 "$media_resolver")" || {
            echo "KAOS_INSTALLER_MEDIA_PREFLIGHT=0"
            echo "KAOS_INSTALLER_MEDIA_ERROR=source-not-found"
            echo "KAOS_LIVE_CMDLINE=$(cat /proc/cmdline)"
            echo "KAOS_LIVE_DEVICES_BEGIN"
            lsblk -nrpo NAME,FSTYPE,LABEL,MOUNTPOINTS 2>&1 || true
            echo "KAOS_LIVE_DEVICES_END"
            echo "KAOS_LIVE_MOUNTS_BEGIN"
            findmnt -rn -o TARGET,SOURCE,FSTYPE,OPTIONS 2>&1 || true
            echo "KAOS_LIVE_MOUNTS_END"
            for path in /run/live /lib/live/mount /cdrom /media/cdrom /mnt/cdrom; do
                if [ -e "$path" ]; then
                    echo "KAOS_LIVE_PATH=${path}"
                    find "$path" -maxdepth 3 -type f -name filesystem.squashfs -print 2>/dev/null || true
                fi
            done
            exit 1
        }
        /usr/bin/unsquashfs -s "$media_source" >/dev/null 2>&1 || {
            echo "KAOS_INSTALLER_MEDIA_PREFLIGHT=0"
            echo "KAOS_INSTALLER_MEDIA_ERROR=invalid-squashfs"
            exit 1
        }
        echo "KAOS_INSTALLER_MEDIA_SOURCE=${media_source}"
        echo "KAOS_INSTALLER_MEDIA_PREFLIGHT=1"
    fi
    echo "SDDM_ACTIVE=$(systemctl is-active sddm.service 2>/dev/null || true)"
    systemctl status sddm.service --no-pager -l 2>&1 | head -25
    echo "SDDM_PIDS=$(pgrep -a sddm | head -5 || true)"
    echo "XVFB_PIDS=$(pgrep -a Xvfb | head -5 || true)"
    echo "KWIN_PIDS=$(pgrep -a -f kwin_x11 | head -5 || true)"
    echo "PLASMASHELL_PIDS=$(pgrep -a -f plasmashell | head -5 || true)"

    display=":0"
    for candidate in /tmp/.X11-unix/X*; do
        [ -S "$candidate" ] || continue
        display=":${candidate##*/X}"
        break
    done
    xauth_file="$(find /run/sddm -maxdepth 1 -type f -name 'xauth_*' 2>/dev/null | head -1 || true)"
    if [ -n "$xauth_file" ]; then
        export XAUTHORITY="$xauth_file"
    fi
    export DISPLAY="$display"
    echo "KAOS_PLASMA_DISPLAY=${display}"
    echo "KAOS_XAUTHORITY=${xauth_file:-none}"
    xdpyinfo | grep -m1 dimensions || echo "KAOS_NO_DISPLAY=1"
    xwininfo -root -tree | head -30 || true

    session_id=""
    for candidate_id in $(loginctl list-sessions --no-legend 2>/dev/null | awk '$3 == "kaos" { print $1 }'); do
        session_type="$(loginctl show-session "$candidate_id" -p Type 2>/dev/null || true)"
        case "$session_type" in
            *Type=x11*) session_id="$candidate_id"; break ;;
        esac
    done
    echo "KAOS_LOGIND_SESSION=${session_id:-none}"
    if [ -n "${session_id}" ]; then
        loginctl show-session "$session_id" -p Type -p Class -p State -p Active -p LockedHint 2>&1 || true
        loginctl lock-session "$session_id" 2>&1 || true
        sleep 2
        echo "KAOS_LOGIND_AFTER_LOCK=1"
        loginctl show-session "$session_id" -p LockedHint 2>&1 || true
        loginctl unlock-session "$session_id" 2>&1 || true
        sleep 2
        echo "KAOS_LOGIND_AFTER_UNLOCK=1"
        loginctl show-session "$session_id" -p LockedHint 2>&1 || true
    fi

    wid="$(xwininfo -root -tree 2>/dev/null | grep -Ei 'plasma|kwin|desktop' | head -1 | cut -d'"' -f1 | tr -d ' ')"
    echo "KAOS_PLASMA_WINDOW_ID=${wid:-none}"
    echo "KAOS_XWD_BEGIN"
    xwd -root -silent | gzip -9 | base64 -w 100
    echo "KAOS_XWD_END"
    if [ -x /usr/local/sbin/kaos-installer ]; then
        installer_log=/tmp/kaos-installer-launch.log
        env -u DISPLAY -u XAUTHORITY runuser -u kaos -- \
            pkexec /usr/local/sbin/kaos-installer >"$installer_log" 2>&1 &
        installer_pid=$!
        attempt=0
        installer_started=0
        while [ "$attempt" -lt 20 ]; do
            if pgrep -u root -x calamares >/dev/null; then
                installer_started=1
                break
            fi
            if ! kill -0 "$installer_pid" 2>/dev/null; then
                break
            fi
            attempt=$((attempt + 1))
            sleep 1
        done
        echo "KAOS_INSTALLER_X11_LAUNCH=${installer_started}"
        if [ "$installer_started" -ne 1 ]; then
            cat "$installer_log"
            exit 1
        fi
    fi
    echo "KAOS_PLASMA_CAPTURE_END"
} > /dev/ttyS0 2>&1
poweroff -f
EOF
chmod 0755 /usr/local/bin/kaos-plasma-capture

cat > /etc/systemd/system/kaos-plasma-capture.service <<'EOF'
[Unit]
Description=KAOS native Plasma pilot capture
After=sddm.service
Wants=sddm.service

[Service]
Type=oneshot
Environment=KAOS_CAPTURE_DELAY=DELAY_PLACEHOLDER
ExecStart=/usr/local/bin/kaos-plasma-capture

[Install]
WantedBy=multi-user.target
EOF
sed -i "s/DELAY_PLACEHOLDER/${KAOS_CAPTURE_DELAY}/" /etc/systemd/system/kaos-plasma-capture.service

systemctl enable sddm.service
systemctl enable kaos-plasma-capture.service
for unit in kaos-live-shell.service kaos-live-report.service kaos-desktop-capture.service; do
    systemctl disable "$unit" 2>/dev/null || true
    rm -f "/etc/systemd/system/multi-user.target.wants/$unit"
done

# The serial-console autologin session would otherwise remain the only active
# logind session, leaving the Plasma x11 session online but inactive.
# A kernel console=ttyS0 makes systemd regenerate serial-getty even when the
# unit is disabled, so mask it to keep the Plasma session as the only session.
systemctl mask serial-getty@ttyS0.service 2>/dev/null || true
else
rm -f /etc/polkit-1/rules.d/60-kaos-installer-test.rules
mkdir -p /etc/sddm.conf.d
cat > /etc/sddm.conf.d/kaos-live.conf <<'EOF'
[Autologin]
User=kaos
Session=plasmax11.desktop
Relogin=false

[General]
DisplayServer=x11
Numlock=none
EOF
rm -f /etc/sddm.conf.d/kaos-pilot.conf
rm -f /etc/systemd/system/getty@tty1.service.d/autologin.conf
rm -f /etc/systemd/system/serial-getty@ttyS0.service.d/autologin.conf
systemctl set-default graphical.target
systemctl enable sddm.service NetworkManager.service
for unit in getty@tty1.service kaos-live-shell.service kaos-live-report.service \
            kaos-desktop-capture.service kaos-plasma-capture.service; do
    systemctl disable "$unit" 2>/dev/null || true
    rm -f "/etc/systemd/system/multi-user.target.wants/$unit"
done
systemctl mask getty@tty1.service serial-getty@ttyS0.service 2>/dev/null || true
fi
CHROOT

echo "PLASMA_ROOT_READY=1 MODE=$MODE"
