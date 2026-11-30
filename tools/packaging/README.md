# Signed apt repository scaffolding (ADR-0003)

`build-apt-repo.sh` turns a directory of `.deb` files into a minimal signed
apt repository. This is the Phase 1 packaging PoC: it proves the signing and
verification path, not the full KAOS package set.

The shared inventory is now defined separately in
`docs/packaging/common-baseline.json`; see `docs/packaging/README.md`.
`common_baseline.py` validates that manifest and renders the WSL or native
install plan used by the image-build scripts.

## Requirements

On an Ubuntu build host:

```bash
sudo apt-get install -y dpkg-dev apt-utils gnupg xz-utils
```

## Build

```bash
# Use a dedicated signing home; never commit the private key.
export GNUPGHOME="$PWD/.gnupg-repo"
mkdir -p "$GNUPGHOME" && chmod 700 "$GNUPGHOME"
gpg --batch --quick-generate-key 'KAOS Repository <repo@kaos.invalid>' ed25519 sign never

./tools/packaging/build-apt-repo.sh debs apt-repo \
  'KAOS Repository <repo@kaos.invalid>'
```

Inputs and outputs:

| Path | Purpose |
|---|---|
| `debs/*.deb` | Packages to publish. |
| `apt-repo/pool/main/` | Published packages. |
| `apt-repo/dists/<suite>/main/binary-amd64/Packages[.gz,.xz]` | Package index. |
| `apt-repo/dists/<suite>/Release` | Signed metadata with checksums. |
| `apt-repo/dists/<suite>/Release.gpg` | Detached signature. |
| `apt-repo/dists/<suite>/InRelease` | Clearsigned metadata used by apt. |
| `apt-repo/kaos-archive-keyring.gpg` | Binary public keyring for apt clients. |
| `apt-repo/kaos-archive-keyring.asc` | ASCII-armored public key for humans/other tools. |

`common_baseline.py` does not build or sign packages. It reads the versioned
manifest and writes package lists for one adapter, so WSL and native images
cannot silently drift:

```bash
py common_baseline.py --adapter native --json
py common_baseline.py --adapter wsl --upstream-list /tmp/upstream.txt \
  --kaos-list /tmp/kaos.txt
```

Defaults: suite `resolute`, component `main`, architecture `amd64`. Override
with `KAOS_REPO_SUITE`, `KAOS_REPO_COMPONENT`, `KAOS_REPO_ARCH`,
`KAOS_REPO_ORIGIN`, `KAOS_REPO_LABEL` and `KAOS_REPO_DESCRIPTION`.

## Client configuration

```bash
sudo install -d -m 0755 /etc/apt/keyrings
sudo install -m 0644 apt-repo/kaos-archive-keyring.gpg \
  /etc/apt/keyrings/kaos.gpg
echo "deb [signed-by=/etc/apt/keyrings/kaos.gpg] file:///path/to/apt-repo resolute main" |
  sudo tee /etc/apt/sources.list.d/kaos.list
sudo apt-get update
sudo apt-get install kaos-core
```

## Verification

Check the signatures directly:

```bash
gpg --verify apt-repo/dists/resolute/Release.gpg \
  apt-repo/dists/resolute/Release
gpg --verify apt-repo/dists/resolute/InRelease
```

A tampered `Packages` file must make `apt-get update` fail with a checksum or
signature error. That negative test is part of the Phase 1 validation record.

Production keys must be offline or hardware-backed; the throwaway key above is
for local testing only.
