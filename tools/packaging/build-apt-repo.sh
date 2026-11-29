#!/usr/bin/env bash
# Build a GPG-signed apt repository from a directory of .deb files (ADR-0003).
# Usage: build-apt-repo.sh <debs-dir> <out-dir> <signing-key>
set -euo pipefail

usage() {
    cat <<EOF
Usage: $(basename "$0") <debs-dir> <out-dir> <signing-key>

Builds a signed apt repository under <out-dir> from all *.deb files in
<debs-dir>. <signing-key> is a GPG key id or fingerprint already available in
GNUPGHOME. The public key is exported to <out-dir>/kaos-archive-keyring.asc.

Environment overrides:
  KAOS_REPO_SUITE, KAOS_REPO_COMPONENT, KAOS_REPO_ARCH,
  KAOS_REPO_ORIGIN, KAOS_REPO_LABEL, KAOS_REPO_DESCRIPTION, GNUPGHOME
EOF
}

die() { echo "ERROR: $*" >&2; exit 1; }

DEBS_DIR="${1:-}"
OUT_DIR="${2:-}"
KEY="${3:-}"
SUITE="${KAOS_REPO_SUITE:-resolute}"
COMPONENT="${KAOS_REPO_COMPONENT:-main}"
ARCH="${KAOS_REPO_ARCH:-amd64}"
ORIGIN="${KAOS_REPO_ORIGIN:-KAOS}"
LABEL="${KAOS_REPO_LABEL:-KAOS}"
DESCRIPTION="${KAOS_REPO_DESCRIPTION:-KAOS signed apt repository}"

[[ -n "$DEBS_DIR" && -d "$DEBS_DIR" ]] || { usage; die "debs directory is required"; }
[[ -n "$OUT_DIR" ]] || { usage; die "output directory is required"; }
[[ -n "$KEY" ]] || { usage; die "GPG signing key is required"; }

for tool in dpkg-scanpackages apt-ftparchive gzip xz gpg find sort cp mkdir rm; do
    command -v "$tool" >/dev/null 2>&1 || die "missing required tool: $tool"
done

mapfile -t DEBS < <(find "$DEBS_DIR" -maxdepth 1 -type f -name '*.deb' -print | sort)
(( ${#DEBS[@]} > 0 )) || die "no .deb files found in $DEBS_DIR"

SUITE_DIR="$OUT_DIR/dists/$SUITE"
BINARY_DIR="$SUITE_DIR/$COMPONENT/binary-$ARCH"
POOL_DIR="$OUT_DIR/pool/$COMPONENT"

rm -rf "$SUITE_DIR" "$POOL_DIR"
mkdir -p "$BINARY_DIR" "$POOL_DIR"
cp "${DEBS[@]}" "$POOL_DIR/"

echo "[1/5] Indexing packages"
(
    cd "$OUT_DIR"
    dpkg-scanpackages "pool/$COMPONENT" /dev/null > "$SUITE_DIR/$COMPONENT/binary-$ARCH/Packages"
)

echo "[2/5] Compressing package index"
gzip -9 -c "$BINARY_DIR/Packages" > "$BINARY_DIR/Packages.gz"
xz -9 -c "$BINARY_DIR/Packages" > "$BINARY_DIR/Packages.xz"

echo "[3/5] Writing Release metadata"
apt-ftparchive \
    -o "APT::FTPArchive::Release::Origin=$ORIGIN" \
    -o "APT::FTPArchive::Release::Label=$LABEL" \
    -o "APT::FTPArchive::Release::Suite=$SUITE" \
    -o "APT::FTPArchive::Release::Codename=$SUITE" \
    -o "APT::FTPArchive::Release::Architectures=$ARCH" \
    -o "APT::FTPArchive::Release::Components=$COMPONENT" \
    -o "APT::FTPArchive::Release::Description=$DESCRIPTION" \
    release "$SUITE_DIR" > "$SUITE_DIR/Release"

echo "[4/5] Signing repository"
gpg --batch --yes --armor --detach-sign --local-user "$KEY" \
    --output "$SUITE_DIR/Release.gpg" "$SUITE_DIR/Release"
gpg --batch --yes --clearsign --local-user "$KEY" \
    --output "$SUITE_DIR/InRelease" "$SUITE_DIR/Release"
gpg --batch --yes --export "$KEY" > "$OUT_DIR/kaos-archive-keyring.gpg"
gpg --batch --yes --armor --export "$KEY" > "$OUT_DIR/kaos-archive-keyring.asc"

echo "[5/5] Done"
echo "Repository: $OUT_DIR"
echo "Suite: $SUITE/$COMPONENT (binary-$ARCH)"
echo "Apt keyring: $OUT_DIR/kaos-archive-keyring.gpg"
echo "Armored key: $OUT_DIR/kaos-archive-keyring.asc"
