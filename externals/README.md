# Downloaded externals

These files are cached build inputs. They are **not** source code and should
not be committed to version control.

| File | Size | Purpose |
|---|---|---|
| `ubuntu-26.04.1-wsl-amd64.wsl` | 418,495,746 bytes (399 MiB) | Official Ubuntu 26.04.1 WSL rootfs; input to `tools/build/build-wsl.sh`. |
| `SHA256SUMS` | 588 bytes | Official checksums for the 26.04 release directory. |
| `SHA256SUMS.gpg` | 833 bytes | Detached GPG signature for `SHA256SUMS`. |
| `manifest.json` | generated | Local integrity record produced by `verify_externals.py`. |

Source: https://releases.ubuntu.com/26.04/

## Verification

Integrity was verified locally against the official `SHA256SUMS`:

```
48d56724b5c8e60f24893e83e73bbb58c60b3ca22fba3da977075420acd54104 *ubuntu-26.04.1-wsl-amd64.wsl
```

Re-run it with:

```bash
python tools/ci/verify_externals.py --require-wsl --write-manifest
```

Authenticity was verified inside the WSL build environment on 2026-11-29:

```bash
gpg --keyserver keyserver.ubuntu.com --recv-keys 843938DF228D22F7B3742BC0D94AA3F0EFE21092
gpg --verify SHA256SUMS.gpg SHA256SUMS
```

`gpg` reported a **Good signature** from Ubuntu CD Image Automatic Signing Key
(2012), fingerprint `8439 38DF 228D 22F7 B374 2BC0 D94A A3F0 EFE2 1092`.
GnuPG still warns that the key is not locally certified; the fingerprint was
obtained from the Ubuntu keyserver over HKPS. Do not rely on
`871920D1991BC93C` for this release directory — it is the Ubuntu Archive
Automatic Signing Key (2018), not the CD-image key that signed these sums.

## Using the WSL image

The `.wsl` file is a gzip-compressed tar of the root filesystem, so it can be
passed directly to the build script on an Ubuntu host:

```bash
sudo ./tools/build/build-wsl.sh \
  externals/ubuntu-26.04.1-wsl-amd64.wsl \
  kaos.wsl \
  manifest.json
```

`wsl --install --from-file kaos.wsl` requires WSL 2.4.4 or newer.

The image contains 44,896 archive members and its `etc/os-release` reports
`VERSION_ID="26.04"`. Ubuntu point-release images keep the LTS base version
in `VERSION_ID`; the point release is identified by the image name and
manifest. `kaos doctor` therefore accepts both `26.04` and `26.04.1`.

## Not downloaded

Desktop/server ISOs, ROCm, llama.cpp/HIP binaries and Qt/KDE development
packages were not downloaded. They are either large, platform-specific, or
must be built against the pinned stack; see `KAOS.txt` sections 2.2, 8 and 6.
