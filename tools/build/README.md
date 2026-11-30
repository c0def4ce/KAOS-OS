# KAOS image build (PoC)

## WSL distribution

```bash
sudo ./build-wsl.sh /path/to/ubuntu-26.04.1-wsl-amd64.tar.gz kaos.wsl manifest.json
```

Input: an Ubuntu 26.04.1 root filesystem tar.gz (gzip). Output:

- `kaos.wsl` — the renamed gzip tar that WSL 2.4.4+ installs with
  `wsl --install --from-file kaos.wsl` or by double-clicking.
- `manifest.json` — a `ModernDistributions` entry for `wsl --install kaos`
  after the distro is added to Microsoft's manifest.

The script enforces:

- Ubuntu 26.04.x base (`KAOS.txt` v0.2 section 2.1, ADR-0006)
- WSL config files owned `root:root`, mode 0644
- OOBE command and UID 1000
- systemd enabled
- no `/etc/resolv.conf` in the archive
- no password hashes in `/etc/shadow`
- no model weights unless `ADR-0002` licence review file is present
- the shared signed package baseline from `docs/packaging/common-baseline.json`
  is copied into `/etc/kaos/` with separate upstream and KAOS package lists

`kaos-oobe.sh` installs the upstream list on first boot from the image's signed
Ubuntu repositories. The KAOS package list is staged for `kaos update` because
WSL uses app-level integration (ADR-0001).

## Native ISO

```bash
./build-iso.sh /path/to/iso-staging kaos-26.04.1.iso
```

Input: a prepared live/ISO staging tree. Output: an ISO produced with
`xorriso`, using UDF when any file is larger than 4 GiB so a bundled GGUF
model does not hit the ISO9660 single-file limit.

The script refuses to include model weights unless ADR-0002's licence
review file is present in the staging tree. `prepare-live-root.sh` installs the
same upstream baseline as WSL and then the pinned KAOS packages from the signed
repository for the native adapter.

## Native Plasma pilot (local only)

```bash
./prepare-plasma-root.sh /path/to/prepared/root 300
./verify-plasma-iso.sh kaos-26.04.1-plasma-pilot.iso /path/to/evidence
```

`prepare-plasma-root.sh` extends a root prepared by `prepare-live-root.sh` with
unmodified upstream Plasma, KWin X11, SDDM and Xvfb from the signed Ubuntu
archive; it wraps Xvfb to drop SDDM's Xorg-only VT argument. The verifier boots
the ISO under QEMU TCG and checks SDDM autologin, KWin, `plasmashell`, a logind
x11 session and a nonblank XWD framebuffer. Results stay in local `dist/vm-test/`
and `kaos-plasma-session` remains planned/failure-closed; no KAOS Plasma package
is built or signed.

## Notes

- The icon is a minimal 1x1 placeholder generated from
  `assets/kaos.ico.b64`; replace it with real branding before release.
- `wsl --update` updates WSL itself. KAOS userspace updates go through the
  signed apt repository (ADR-0003).
