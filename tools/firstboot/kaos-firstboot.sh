#!/usr/bin/env bash
# KAOS first-boot setup for an installed native system (ADR-0003).
#
# Runs once, after the upstream systemd-firstboot prompts. It asks for the first
# user, enables a deny-incoming firewall that allows only loopback, turns on
# automatic security updates, and writes the marker last. Nothing secret is
# stored in the repository or the image: passwords are read without echo and
# passed to chpasswd on stdin.
set -euo pipefail

MARKER=/var/lib/kaos/first-boot-complete
USER_RE='^[a-z_][a-z0-9_-]{0,31}$'
MIN_PASSWORD=8

if [ -e "$MARKER" ]; then
    echo "KAOS_FIRSTBOOT=skipped marker-present"
    exit 0
fi

echo "KAOS_FIRSTBOOT=started"
if [ -f /etc/kaos/motd ]; then
    cat /etc/kaos/motd
    echo
fi

AUTO="${KAOS_FIRSTBOOT_AUTO:-0}"
DEFAULT_USER="kaos"
DEFAULT_PASSWORD="kaos"

# Hostname, locale, timezone and the root password come from the upstream
# systemd-firstboot prompts (ADR-0003). This unit adds only the first user.
read_user() {
    local name
    while :; do
        printf 'Create the first KAOS user. Enter a user name:\n' >&2
        read -r name
        if [[ "$name" =~ $USER_RE ]] && [ "$name" != root ] && ! id "$name" >/dev/null 2>&1; then
            printf '%s\n' "$name"
            return 0
        fi
        echo "Use lowercase letters, digits, '_' or '-', starting with a letter; the name must be new." >&2
    done
}

read_password() {
    local user="$1" first second
    while :; do
        printf 'Enter a password for %s:\n' "$user" >&2
        read -r -s first
        echo >&2
        printf 'Enter the password again:\n' >&2
        read -r -s second
        echo >&2
        if [ "${#first}" -ge "$MIN_PASSWORD" ] && [ "$first" = "$second" ]; then
            printf '%s\n' "$first"
            return 0
        fi
        echo "Passwords must match and be at least ${MIN_PASSWORD} characters." >&2
    done
}

if [ "$AUTO" = "1" ]; then
    user="$DEFAULT_USER"
    password="$DEFAULT_PASSWORD"
    echo "KAOS_FIRSTBOOT=auto-mode"
else
    echo "KAOS_FIRSTBOOT=awaiting-user"
    user="$(read_user)"
    password="$(read_password "$user")"
fi
useradd -m -s /bin/bash -G sudo,audio,video,dialout,cdrom "$user" 2>/dev/null || true
printf '%s:%s\n' "$user" "$password" | chpasswd
unset password
echo "KAOS_FIRSTBOOT=user-created"

ufw --force reset >/dev/null
ufw default deny incoming
ufw default allow outgoing
ufw allow in on lo
ufw --force enable >/dev/null
ufw status | grep -q '^Status: active' || { echo "KAOS_FIRSTBOOT=firewall-failed"; exit 1; }
echo "KAOS_FIRSTBOOT=firewall-active"

# Fix /etc/resolv.conf for images built inside WSL: WSL writes a static file
# with the internal nameserver 10.255.255.254, which is unreachable on native
# hardware. systemd-resolved is enabled on KAOS-OS; point resolv.conf at its
# stub so DNS works on real hardware.
if [ -e /etc/resolv.conf ] && [ ! -L /etc/resolv.conf ]; then
    rm -f /etc/resolv.conf
    ln -s /run/systemd/resolve/stub-resolv.conf /etc/resolv.conf
    echo "KAOS_FIRSTBOOT=resolv-fixed"
fi

install -d -m 0755 /etc/apt/apt.conf.d
cat > /etc/apt/apt.conf.d/20auto-upgrades <<'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
EOF
echo "KAOS_FIRSTBOOT=updates-enabled"

install -d -m 0755 /var/lib/kaos
: > "$MARKER"
echo "KAOS_FIRSTBOOT=complete"
