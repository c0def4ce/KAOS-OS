#!/usr/bin/env bash
# One-time preparation of the disposable kaos-build distro for the WSL
# Developer profile. Run as root inside kaos-build:
#
#   bash /mnt/c/Users/321/Desktop/KAOS-OS/tools/connect/setup-developer-tools.sh
#
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

# Earlier PoC runs created signed local apt repos under /tmp. Those trees are
# gone; disable the stale sources rather than deleting the signed evidence.
for name in kaos-desktop kaos-test; do
  source="/etc/apt/sources.list.d/$name.list"
  if [[ -f "$source" ]]; then
    mv "$source" "$source.disabled"
    echo "DISABLED_STALE_REPO $name"
  fi
done

apt-get update -qq
apt-get install -y -qq ninja-build pkg-config podman >/dev/null

if ! id kaosdev >/dev/null 2>&1; then
  useradd -m -s /bin/bash kaosdev
  echo 'USER_CREATED kaosdev'
fi
grep -q '^kaosdev:' /etc/subuid || echo 'kaosdev:100000:65536' >> /etc/subuid
grep -q '^kaosdev:' /etc/subgid || echo 'kaosdev:100000:65536' >> /etc/subgid

echo "SETUP_OK ninja=$(ninja --version) pkg-config=$(pkg-config --version) podman=$(podman --version)"
