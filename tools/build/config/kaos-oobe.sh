#!/bin/bash
# KAOS first-run experience. Runs once when the distribution is first opened.
set -ue

DEFAULT_UID="1000"
DEFAULT_GROUPS='adm,cdrom,sudo,dip,plugdev'

if [ -f /etc/kaos/motd ]; then
    cat /etc/kaos/motd
    echo
fi
echo 'Welcome to KAOS (Kinetic AI Orchestration System).'
echo 'This distribution is based on Ubuntu 26.04.1 LTS.'
echo

if getent passwd "$DEFAULT_UID" > /dev/null; then
    echo "User with UID $DEFAULT_UID already exists; skipping account creation."
else
    echo 'Create your KAOS UNIX user account.'
    echo 'It does not need to match your Windows username.'
    while true; do
        read -r -p 'Enter new UNIX username: ' username
        if [[ -z "$username" ]]; then
            echo 'Username cannot be empty.'
            continue
        fi
        if getent passwd "$username" > /dev/null; then
            echo "User '$username' already exists; choose another name."
            continue
        fi

        read -r -s -p 'Enter new UNIX password: ' password; echo
        read -r -s -p 'Retype new UNIX password: ' confirmation; echo
        if [[ -z "$password" ]]; then
            echo 'Password cannot be empty.'
            continue
        fi
        if [[ "$password" != "$confirmation" ]]; then
            echo 'Passwords do not match.'
            continue
        fi

        if /usr/sbin/useradd --uid "$DEFAULT_UID" --create-home \
                --shell /bin/bash --user-group "$username" &&
                printf '%s:%s\n' "$username" "$password" | /usr/sbin/chpasswd &&
                /usr/sbin/usermod -aG "$DEFAULT_GROUPS" "$username"; then
            unset password confirmation
            break
        fi

        /usr/sbin/userdel -r "$username" > /dev/null 2>&1 || true
        echo 'Account creation failed; please try again.'
    done
fi

echo
if [[ -r /etc/kaos/common-baseline-upstream.txt ]]; then
    mapfile -t KAOS_COMMON_PACKAGES < /etc/kaos/common-baseline-upstream.txt
    if (( ${#KAOS_COMMON_PACKAGES[@]} > 0 )); then
        echo 'Installing the KAOS common open-source package baseline.'
        echo 'This uses the signed Ubuntu repositories configured in this image.'
        if ! apt-get update -qq ||
           ! apt-get install -y -qq --no-install-recommends "${KAOS_COMMON_PACKAGES[@]}"; then
            echo 'Warning: the common package baseline could not be installed.'
            echo 'Run: sudo apt-get update && sudo apt-get install -y kaos-common-baseline'
        fi
        echo
    fi
fi

echo 'Local AI models are installed on demand.'
echo 'No model weights are bundled unless a licence review has passed.'
echo 'Install one later with: kaos ai install --list'
echo
echo 'Setup complete.'
