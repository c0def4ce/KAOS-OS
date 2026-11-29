#!/usr/bin/env bash
# Validate the full WSL Developer profile in the prepared kaos-build distro.
# Run after tools/connect/setup-developer-tools.sh.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORKSPACE="$(cd "$SCRIPT_DIR/../.." && pwd)"
EVIDENCE_DIR="${EVIDENCE_DIR:-/mnt/c/Users/321/AppData/Local/Temp/opencode/developer-evidence}"
CONTAINER_IMAGE="${CONTAINER_IMAGE:-docker.io/library/alpine:latest}"
CONTAINER_USER="${CONTAINER_USER:-kaosdev}"

mkdir -p "$EVIDENCE_DIR"
exec > >(tee "$EVIDENCE_DIR/validate.log") 2>&1

fail() {
    echo "FAIL: $*" >&2
    exit 1
}

echo '[1/3] Developer toolchain binaries'
python3 - "$WORKSPACE" <<'PY'
import shutil
import sys

sys.path.insert(0, sys.argv[1])
from kaos.profiles import get_profile

developer = get_profile("wsl", "developer")
if developer is None:
    raise SystemExit("wsl/developer profile is missing")
assert "developer" in developer.package_groups, developer
assert "gpu-dev" in developer.package_groups, developer
assert "containers" in developer.package_groups, developer
tools = ("python3", "gcc", "g++", "cmake", "git", "curl", "make", "ninja", "pkg-config", "podman")
missing = [tool for tool in tools if shutil.which(tool) is None]
if missing:
    raise SystemExit(f"developer tools missing: {', '.join(missing)}")
print("TOOLCHAIN_OK " + " ".join(tools))
PY

echo '[2/3] Rootless container runtime'
id "$CONTAINER_USER" >/dev/null 2>&1 || fail "container user is missing: $CONTAINER_USER"
su - "$CONTAINER_USER" -c '
set -euo pipefail
export XDG_RUNTIME_DIR="/run/user/$(id -u)"
mkdir -p "$XDG_RUNTIME_DIR"
chmod 700 "$XDG_RUNTIME_DIR"
podman info --format "{{.Host.Security.Rootless}}"
' > "$EVIDENCE_DIR/podman-info.txt" || fail 'podman info failed'
grep -q '^true$' "$EVIDENCE_DIR/podman-info.txt" || \
    fail "podman is not rootless: $(cat "$EVIDENCE_DIR/podman-info.txt")"
echo "ROOTLESS_OK user=$CONTAINER_USER"

echo '[3/3] Real container execution'
su - "$CONTAINER_USER" -c "
set -euo pipefail
export XDG_RUNTIME_DIR=\"/run/user/\$(id -u)\"
podman pull '$CONTAINER_IMAGE'
podman run --rm '$CONTAINER_IMAGE' echo KAOS_CONTAINER_OK
" > "$EVIDENCE_DIR/container.log" 2>&1 || {
    tail -n 40 "$EVIDENCE_DIR/container.log" >&2
    fail 'container run failed'
}
grep -q '^KAOS_CONTAINER_OK$' "$EVIDENCE_DIR/container.log" || \
    fail 'container did not emit the expected payload'
echo "CONTAINER_OK image=$CONTAINER_IMAGE"

echo 'PASS: WSL Developer profile toolchain and rootless container validated'
