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

`build-live-iso.sh` creates an interactive live image by default; it omits the
test-only boot reporter that shuts down automated QEMU boots. Set
`KAOS_LIVE_TEST_MODE=1` when building an image for `verify-live-iso.sh`.
When `/usr/lib/ISOLINUX/isohdpfx.bin` is available, `build-iso.sh` adds the
hybrid MBR needed for legacy-BIOS USB boot.

The prepared live root installs Xorg's libinput driver for mouse and keyboard
input, and the KAOS session opens full-screen. This is still a minimal Qt/KDE
shell PoC, not the planned Plasma desktop.

## Native Plasma live image

```bash
./prepare-plasma-root.sh /path/to/prepared/root 300
./verify-plasma-iso.sh kaos-26.04.1-plasma-pilot.iso /path/to/evidence
```

The default `test` mode extends a root prepared by `prepare-live-root.sh` with
unmodified upstream Plasma, KWin X11, SDDM and Xvfb from the signed Ubuntu
archive; it wraps Xvfb to drop SDDM's Xorg-only VT argument. The verifier boots
that test ISO under QEMU TCG and checks SDDM autologin, KWin, `plasmashell`, a
logind X11 session and a nonblank XWD framebuffer. Results stay local.

For an interactive physical-display image, prepare the same root in live mode,
then add the installer and build the ISO:

```bash
KAOS_PLASMA_MODE=live ./prepare-plasma-root.sh /path/to/prepared/root
./prepare-calamares-root.sh /path/to/prepared/root
./build-live-iso.sh /path/to/prepared/root kaos-26.04.1-plasma-live.iso
```

Live mode configures SDDM autologin to Plasma X11, the graphical target,
NetworkManager, Dolphin, Konsole, System Settings and the Plasma network
applet, Falkon, Flameshot for annotated screenshots, and vokoscreenNG for
screen recording. The minimal hardware stack adds the in-kernel Intel i915 and HDA
drivers, Linux firmware, Mesa's modesetting/OpenGL path, the legacy i965
VA-API driver for Sandy Bridge, PipeWire/ALSA audio, WPA supplicant and
diagnostic utilities; it deliberately avoids the legacy Xorg `intel` DDX.
The generic kernel includes Realtek `r8169`, `rtw88` and `rtl8xxxu` modules;
the image includes their firmware plus NetworkManager, `iw`, `rfkill` and
`ethtool` for terminal diagnostics. From Konsole, inspect adapters with
`lspci -nnk`, links with `ip -br link`, and NetworkManager with
`nmcli device status`; use `rfkill list` to check radio blocks.
The live profile shadows Ubuntu's globally-managed-devices drop-in so
NetworkManager can manage wired Ethernet adapters.
The Calamares installer is available as **Install KAOS** in the app launcher;
it does not run automatically. Its Qt X11 runtime includes `libxcb-cursor0`.
The privileged launcher restores `DISPLAY` and the SDDM Xauthority file if
`pkexec` has removed them. It resolves and validates the live
SquashFS before showing the installer, then exposes it at the stable path
expected by `unpackfs`. If live-boot has not left an ISO filesystem mounted,
the resolver discovers ISO9660/UDF block devices and mounts candidates
read-only before checking them. A missing or invalid source fails before any
partitioning. The QEMU Plasma verifier covers the
separate Xvfb test mode, and `verify-calamares-install.sh` provisions a
disposable disk from a prepared root rather than driving the Calamares wizard.
The installer configuration unpacks the live SquashFS, removes the live
`kaos` account and SDDM autologin, requests a new account, and waits for
Calamares' final install confirmation before disk changes. Its startup and
module loading are smoke-tested, but the interactive disk-install flow has not
been run end to end.

The `kaos-layout-check` job runs after partitioning and before mounting. It
allows BIOS+MBR, BIOS+GPT with a BIOS Boot Partition, UEFI+GPT with a FAT EFI
System Partition, and UEFI+MBR with a FAT type-0xEF partition. It does not
repartition or repair disks; unsupported root devices and incomplete layouts
stop the install with a diagnostic. The Python configuration tests exercise
all four combinations and the main missing/wrong-target cases. The disposable
installed-root verifier also accepts `bios|uefi` and `gpt|mbr` arguments to
exercise the boot path independently of Calamares' interactive partition UI.

## Notes

- The icon is a minimal 1x1 placeholder generated from
  `assets/kaos.ico.b64`; replace it with real branding before release.
- `wsl --update` updates WSL itself. KAOS userspace updates go through the
  signed apt repository (ADR-0003).
