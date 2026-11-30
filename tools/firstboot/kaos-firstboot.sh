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

# Identity (upstream systemd-firstboot equivalent, run here so it works
# regardless of whether the upstream service triggered).
current_host="$(hostname 2>/dev/null || echo localhost)"
printf 'Hostname [%s]: ' "$current_host"
read -r new_host
new_host="${new_host:-$current_host}"
if [ -n "$new_host" ] && [ "$new_host" != "$current_host" ]; then
    hostnamectl set-hostname "$new_host" 2>/dev/null || echo "$new_host" > /etc/hostname
fi
echo "KAOS_FIRSTBOOT=hostname-set"

printf 'Timezone [UTC]: '
read -r new_tz
new_tz="${new_tz:-UTC}"
if [ -f "/usr/share/zoneinfo/$new_tz" ]; then
    ln -sf "/usr/share/zoneinfo/$new_tz" /etc/localtime
    echo "$new_tz" > /etc/timezone
fi
echo "KAOS_FIRSTBOOT=timezone-set"

read_user() {
    local name
    while :; do
        printf 'Create the first KAOS user. Enter a user name: '
        read -r name
        if [[ "$name" =~ $USER_RE ]] && [ "$name" != root ] && ! id "$name" >/dev/null 2>&1; then
            printf '%s\n' "$name"
            return 0
        fi
        echo "Use lowercase letters, digits, '_' or '-', starting with a letter; the name must be new."
    done
}

read_password() {
    local user="$1" first second
    while :; do
        printf 'Enter a password for %s: ' "$user"
        read -r -s first
        echo
        printf 'Enter the password again: '
        read -r -s second
        echo
        if [ "${#first}" -ge "$MIN_PASSWORD" ] && [ "$first" = "$second" ]; then
            printf '%s\n' "$first"
            return 0
        fi
        echo "Passwords must match and be at least ${MIN_PASSWORD} characters."
    done
}

printf 'Set a root password? (y/N): '
read -r set_root
if [ "$set_root" = "y" ] || [ "$set_root" = "Y" ]; then
    root_pass="$(read_password root)"
    printf 'root:%s\n' "$root_pass" | chpasswd
    unset root_pass
fi
echo "KAOS_FIRSTBOOT=root-password-set"

user="$(read_user)"
password="$(read_password "$user")"
useradd -m -s /bin/bash -G sudo,audio,video,dialout,cdrom "$user"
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

install -d -m 0755 /etc/apt/apt.conf.d
cat > /etc/apt/apt.conf.d/20auto-upgrades <<'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
EOF
echo "KAOS_FIRSTBOOT=updates-enabled"

install -d -m 0755 /var/lib/kaos
: > "$MARKER"
echo "KAOS_FIRSTBOOT=complete"
