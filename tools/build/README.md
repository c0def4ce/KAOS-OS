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

## Native ISO

```bash
./build-iso.sh /path/to/iso-staging kaos-26.04.1.iso
```

Input: a prepared live/ISO staging tree. Output: an ISO produced with
`xorriso`, using UDF when any file is larger than 4 GiB so a bundled GGUF
model does not hit the ISO9660 single-file limit.

The script refuses to include model weights unless ADR-0002's licence
review file is present in the staging tree.

## Notes

- The icon is a minimal 1x1 placeholder generated from
  `assets/kaos.ico.b64`; replace it with real branding before release.
- `wsl --update` updates WSL itself. KAOS userspace updates go through the
  signed apt repository (ADR-0003).
