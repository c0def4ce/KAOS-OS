#!/usr/bin/env bash
# Build minimal KAOS desktop .debs, and optionally publish them to a signed apt repo.
# Usage: build-desktop.sh <out-dir> [signing-key]
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"

usage() {
    cat <<EOF
Usage: $(basename "$0") <out-dir> [signing-key]

Builds KAOS desktop PoC packages under <out-dir>/debs. If a signing key is
given, it then calls tools/packaging/build-apt-repo.sh to publish a signed
repository under <out-dir>/repo.

Environment overrides:
  KAOS_DESKTOP_VERSION, KAOS_BUILD_JOBS, KAOS_REPO_SUITE, GNUPGHOME
EOF
}

die() { echo "ERROR: $*" >&2; exit 1; }

OUT_DIR="${1:-}"
KEY="${2:-}"
VERSION="${KAOS_DESKTOP_VERSION:-0.1.0}"
JOBS="${KAOS_BUILD_JOBS:-2}"

[[ -n "$OUT_DIR" ]] || { usage; die "output directory is required"; }
mkdir -p "$OUT_DIR/debs"
OUT_DIR="$(cd "$OUT_DIR" && pwd)"

for tool in cmake make dpkg-deb find install mkdir cp cat; do
    command -v "$tool" >/dev/null 2>&1 || die "missing required tool: $tool"
done

WORK_DIR="$(mktemp -d /tmp/kaos-desktop-build.XXXXXX)"
trap 'rm -rf "$WORK_DIR"' EXIT

write_copyright() {
    local package_root="$1"
    local name="$2"
    install -d -m 0755 "$package_root/usr/share/doc/$name"
    cp "$SCRIPT_DIR/copyright" "$package_root/usr/share/doc/$name/copyright"
}

write_control() {
    local package_root="$1"
    local name="$2"
    local arch="$3"
    local depends="$4"
    local description="$5"
    local detail="$6"
    cat > "$package_root/DEBIAN/control" <<EOF
Package: $name
Version: $VERSION
Section: utils
Priority: optional
Architecture: $arch
Depends: $depends
Maintainer: KAOS PoC <kaos@example.invalid>
Description: $description
 $detail
EOF
}

build_script_package() {
    local name="$1"
    local depends="$2"
    local description="$3"
    local detail="$4"
    local package_root="$WORK_DIR/$name"
    mkdir -p "$package_root/DEBIAN" "$package_root/usr/bin"
    install -m 0755 "$SCRIPT_DIR/bin/$name" "$package_root/usr/bin/$name"
    write_copyright "$package_root" "$name"
    write_control "$package_root" "$name" "all" "$depends" "$description" "$detail"
    dpkg-deb --build --root-owner-group "$package_root" \
        "$OUT_DIR/debs/${name}_${VERSION}_all.deb" >/dev/null
}

echo "[1/5] Building Qt/KDE kaos-session"
cmake -S "$SCRIPT_DIR/kaos-session" -B "$WORK_DIR/build" \
    -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr >/dev/null
cmake --build "$WORK_DIR/build" -j "$JOBS" >/dev/null
DESTDIR="$WORK_DIR/session-root" cmake --install "$WORK_DIR/build" >/dev/null

echo "[2/5] Packaging kaos-session"
SESSION_ROOT="$WORK_DIR/kaos-session-pkg"
mkdir -p "$SESSION_ROOT/DEBIAN"
cp -a "$WORK_DIR/session-root/usr" "$SESSION_ROOT/usr"
write_copyright "$SESSION_ROOT" "kaos-session"
write_control "$SESSION_ROOT" "kaos-session" "amd64" \
    "libqt6widgets6, libqt6gui6, libqt6dbus6, libqt6core6t64, libkf6configcore6, libkf6i18n6, libkf6windowsystem6, kf6-breeze-icon-theme" \
    "Minimal KAOS Qt/KDE session PoC" \
    "A small Qt 6 window that reads KConfig settings and uses KI18n."
dpkg-deb --build --root-owner-group "$SESSION_ROOT" \
    "$OUT_DIR/debs/kaos-session_${VERSION}_amd64.deb" >/dev/null

echo "[3/5] Packaging KAOS helper apps"
build_script_package "kaos-settings" "bash" \
    "KAOS settings PoC" "Prints the KConfig session settings used by kaos-session."
build_script_package "kaos-ai-chat" "bash, curl" \
    "KAOS AI chat PoC" "Checks the loopback OpenAI-compatible KAOS AI endpoint."
build_script_package "kaos-terminal" "bash" \
    "KAOS terminal PoC" "Starts a shell with the Windows Terminal integration note."
build_script_package "kaos-files" "bash, findutils" \
    "KAOS files PoC" "Lists the managed KAOS shared directory."

echo "[4/5] Built packages"
find "$OUT_DIR/debs" -maxdepth 1 -type f -name '*.deb' -printf '%f\n' | sort

if [[ -n "$KEY" ]]; then
    echo "[5/5] Signing apt repository"
    "$ROOT_DIR/tools/packaging/build-apt-repo.sh" \
        "$OUT_DIR/debs" "$OUT_DIR/repo" "$KEY"
else
    echo "[5/5] Skipping repository signing (no signing key supplied)"
fi
