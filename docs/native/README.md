# Native desktop and ISO evidence (Phase 4 PoC)

This record covers the native-only desktop shell, live ISO and install-flow work
completed on 2026-11-29. It is **partial evidence**: the Qt/KF6 shell, signed
packages and a bootable live ISO were built and booted under QEMU TCG to a live
login with an offscreen shell smoke test. The same signed root was then
provisioned into a persistent ext4 disk, booted through OVMF/EFI, rolled back
from an observable bad state, and uninstalled. A separate desktop-test root also
mapped a visible KAOS Qt window on an in-guest Xvfb display and produced a
nonblank framebuffer capture. No real session manager, physical display or
physical Secure Boot validation was exercised. The release gate remains
`blocked` with `release_ready: false`.

## What changed

- `tools/desktop/kaos-session/main.cpp` provides a panel with launcher, clock and
  notification menus, a settings dialog, session lock/log out/restart and
  shutdown menu entries, a system-tray notification path, an accessible status
  label and a `Ctrl+Q` shortcut. Restart and shutdown report that a real session
  manager is still required; they are not wired to system power management.
- `tools/desktop/kaos-session/po/de.po` and `po/kaos-session.pot` cover the new
  strings. All user-facing text goes through KI18n.
- `tools/build/build-iso.sh` now uses the repository ADR-0002 helper to detect
  real model-weight files instead of rejecting every `*.bin`. It detects an
  `isolinux/isolinux.bin`, a `boot/grub/i386-pc/eltorito.img` or a FAT
  `boot/efi.img` as an El Torito boot image, and keeps the explicit
  non-bootable warning when no boot image is present. Paths can be overridden
  with `KAOS_ISO_BOOT_IMAGE`, `KAOS_ISO_BOOT_CATALOG` and `KAOS_ISO_EFI_IMAGE`.
- `tools/build/prepare-live-root.sh` extracts the pinned WSL image, installs the
  five signed 0.1.2 KAOS packages from the local signed apt repository, adds a
  generic kernel, `live-boot`, X11, disk/filesystem and EFI bootloader tools, and
  a `kaos` user with virtual-terminal and serial autologin.
- `tools/build/build-live-iso.sh` assembles the ISO tree: isolinux BIOS boot, a
  FAT EFI image containing signed shim and signed GRUB, kernel/initrd and an
  xz-compressed squashfs of the prepared rootfs.
- `tools/build/verify-live-iso.sh` boots an ISO under QEMU TCG and asserts the
  kernel, live autologin, boot report and shell smoke test in the serial log.
  The live report service powers the guest off after writing, so the log is
  flushed cleanly.
- `tools/build/verify-native-install.sh` provisions a GPT disk with a FAT ESP and
  ext4 root from the prepared signed root through a loop device, installs the
  signed shim/GRUB EFI chain, and boots the disk under OVMF.
- `tools/build/verify-native-rollback.sh` injects an observable `/etc/issue`
  marker, boots the bad state, restores the exact known-good snapshot, boots
  again, then removes both local disks.
- `tools/build/prepare-desktop-root.sh` adds Xvfb and X11 utilities to the
  prepared root, runs the packaged shell with the `xcb` Qt platform, and installs
  a capture service that writes the mapped KAOS window to the serial console.
- `tools/build/verify-desktop-iso.sh` boots that desktop-test ISO under QEMU TCG,
  decodes the XWD payload and asserts a nonblank 640x240 KAOS window.

## Build evidence

Inside `kaos-build`, with `KAOS_DESKTOP_VERSION=0.1.2`:

1. `tools/desktop/build-desktop.sh` built all five `.deb` packages, including
   the expanded `kaos-session`, and published a signed apt repository.
2. `python3 -m kaos desktop licenses`, `packages`, `validate`, `probe
   --adapter native` and `launch --id kaos-session --adapter native` passed.
3. `launch --execute` passed offscreen with an out-of-tree `packages.json`
   temporarily marked `release_ready: true` and every package `signed`. The
   shipped `docs/desktop/packages.json` is unchanged and remains
   `release_ready: false`.
4. The apt `InRelease` file verifies against the exported keyring with GPG key
   `7A4B33AB11EE13763CC6E5B40F93EBE0C8CD7775` (`KAOS Native Desktop PoC
   <desktop@kaos.invalid>`).
5. An earlier staged rootfs was used with `tools/build/build-iso.sh` to produce
   the non-bootable data ISO. `xorriso -pvd_info` reports volume ID
   `KAOS_26041`. No BIOS or EFI boot image was present in that tree.
6. A fresh rootfs was prepared by `tools/build/prepare-live-root.sh` with kernel
   `7.0.0-44-generic`, `live-boot` `1:20250815`, X11 and the `kaos` user.
7. `tools/build/build-live-iso.sh` produced
   `dist/native-desktop/kaos-26.04.1-live-test.iso`. `xorriso -report_el_torito`
   reports both boot records:

   ```text
   -c '/isolinux/boot.cat'
   -b '/isolinux/isolinux.bin' -no-emul-boot -boot-load-size 4 -boot-info-table
   -eltorito-alt-boot -e '/boot/efi.img' -no-emul-boot -boot-load-size 32768
   ```

   The EFI image contains `shimx64.efi.signed` and `grubx64.efi.signed` from the
   Ubuntu signed packages.
8. QEMU 10.2.1 with `-machine pc,accel=tcg -m 2048 -smp 2 -cdrom ... -boot d
   -display none` booted the ISO. The serial log shows `Linux version
   7.0.0-44-generic`, squashfs mounting and `localhost login: kaos (automatic
   login)`.
9. A minimal systemd service ran the packaged `kaos-session` offscreen as the
   `kaos` user inside the booted live root. The boot report captured on `ttyS0`
   was:

   ```text
   KAOS_LIVE_BOOT=1
   UTC=2026-11-29T22:59:11Z
   7.0.0-44-generic
   841 /usr/bin/kaos-session
   ```

   `tools/build/verify-live-iso.sh` reproduced this result repeatedly with
   `LIVE_ISO_BOOT_VERIFIED=1`.

   This proves the packaged shell process starts inside the booted live image.
   That offscreen report alone is **not** a visible desktop session and does not
   imply a session manager.

## Visible Qt window evidence

A separate desktop-test root was derived from the same signed root with
`tools/build/prepare-desktop-root.sh`. It differs from the shipped live-test ISO
only by Xvfb/X11 utilities and two test services. The resulting local-only ISO
was booted with `tools/build/verify-desktop-iso.sh`. The serial log recorded:

```text
Active: active (running) ... kaos-live-shell.service
Main PID: 842 (kaos-session)
842 /usr/bin/kaos-session
QT_QPA_PLATFORM=xcb
dimensions:    800x600 pixels (203x152 millimeters)
0x200007 "KAOS": ("kaos-session" "kaos-session")  640x240+0+0  +0+0
KAOS_WINDOW_ID=0x200007
XWD_HEADER=105 VERSION=7 DEPTH=24 SIZE=640x240 NCOLORS=256
XWD_BYTES=617577 PIXEL_SAMPLE=200000 UNIQUE_BYTES=255
VISIBLE_DESKTOP_CAPTURE_VERIFIED=1
```

The decoded window capture is 617,577 bytes; a 200,000-byte pixel sample has
255 distinct byte values, so the window is not a blank framebuffer. This proves
that the packaged Qt/KF6 shell maps and renders a visible window inside the
booted guest. Xvfb is a virtual X server in that guest: this is not a physical
display, a compositor, or a real session manager.

## Install, persistence, rollback and uninstall

`tools/build/verify-native-install.sh` used the same prepared root rather than an
interactive in-ISO installer: it created an 8 GiB sparse raw disk, wrote a GPT
with a 512 MiB EFI system partition and an ext4 root through a loop device,
copied the signed root into ext4, installed the signed Ubuntu shim and GRUB into
the ESP, and booted from the disk with OVMF. The serial log recorded:

```text
PARTITIONS_READY=1
ROOT_FSTYPE=ext4
BOOTLOADER_INSTALLED=1
NATIVE_INSTALL_VERIFIED=1
BOOT_MODE=OVMF-EFI
Linux version 7.0.0-44-generic
KAOS_LIVE_BOOT=1
UTC=2026-11-29T22:45:17Z
714 /usr/bin/kaos-session
```

This demonstrates a persistent ext4 root and an EFI boot-from-disk path. It is
host-side provisioning from the signed prepared root, not an interactive
installer running inside the live ISO.

`tools/build/verify-native-rollback.sh` then:

1. captured the known-good disk at SHA256
   `ac2f248241d112a35818fe85c52758b4a2297ba20a6ca922fb3db33fd5116231`;
2. wrote `KAOS_ROLLBACK_BAD=1` to `/etc/issue` and booted it, observing the
   marker in the login banner (`BAD_STATE_BOOTED=1`);
3. restored the exact snapshot, confirmed the restored SHA256 matched, booted
   again without the marker (`ROLLBACK_BOOTED=1`), and observed the boot report
   with `542 /usr/bin/kaos-session`;
4. removed both local disk files (`UNINSTALL_OK=1`), leaving the evidence logs.

The installed disk itself was deleted by the uninstall step; the hash above is
the exact recorded state. These are QEMU/OVMF results, not physical-firmware or
production-installer results.

Logs and capture files are kept outside git at
`C:\Users\321\AppData\Local\Temp\opencode\native-iso-evidence\`, including
`visible-desktop-boot-final.log` and `kaos-window-final.xwd`.

## Local artifacts

Large files stay outside git under `dist/native-desktop/`. Exact hashes are
recorded in `docs/release/local-artifacts.json` and verified by
`py tools/ci/local_artifacts.py --require-present` on this host.

```text
d704d6e0c27d59a7c894c8653557524f088a362a38d8a8473e29ecc42f87cf88  dist/native-desktop/kaos-26.04.1-live-test.iso
cd4bdd6b4247e577b4623a7400684fdb83eac3a5469dd4757413f9378f1e9fb1  dist/native-desktop/kaos-26.04.1-desktop-test.iso
6558e5209cabfc290bf72b7e606bb15f014c9c7f49562dc6d68390c588ac8a53  dist/native-desktop/kaos-26.04.1-data-test.iso
4dd67e23523afbf92d5987428ec5134471918601471528c4b865c2e0eea6fd5e  dist/native-desktop/debs/kaos-session_0.1.2_amd64.deb
7b6f9ae1d37c0884f9e8b921fab783ee6302f5dbc9b4d114092fe589bde5f9a6  dist/native-desktop/debs/kaos-settings_0.1.2_all.deb
c3d325a99cd23e35decea1dbfd840963bfe21a2ecf96da3d71a68fd5c2ee74ff  dist/native-desktop/debs/kaos-ai-chat_0.1.2_all.deb
3abcd389522c3d80721e34a1ca5479a3c20c6b4129fba36d1a9eeaf5679b230f  dist/native-desktop/debs/kaos-terminal_0.1.2_all.deb
cf4acd11549554e80106174b474f3183463539d339592df5d5aa33614a1d65ef  dist/native-desktop/debs/kaos-files_0.1.2_all.deb
f79f48cc9cc2655a44ba407de1b5523259eda4c749e31c0caa1f7590e4c6d76d  dist/native-desktop/repo/kaos-archive-keyring.gpg
cd39afabe78ce3b7ec18ab122a9735c09fd0fa5347a30ccc43a7791bd1ebccb8  dist/native-desktop/repo/kaos-archive-keyring.asc
cd55b185085cb3fcdfbb71397683db5796a697091c3bd958fab739f69cef16e0  dist/native-desktop/repo/dists/resolute/InRelease
4dd743a5c48b47fddc0ccb53335359bbd9353284cb3647f83b3b6e454cb29701  dist/native-desktop/repo/dists/resolute/Release.gpg
```

## Still open

- Native install here means host-side provisioning from the signed prepared root
  into an ext4 disk, not an interactive installer inside the live ISO.
- A visible KAOS Qt window is proven under an in-guest Xvfb display; there is no
  real session manager, compositor or physical display integration.
- The shipped live and installed images are still smoke-tested offscreen; the
  visible-window proof uses a separate local-only test ISO.
- Secure Boot was not verified on physical firmware. The signed shim/GRUB chain
  is present in the ISO and installed ESP but has not been validated against a
  real trust store.
- Native ROCm/GPU behaviour is not validated outside WSL.
- The shell menu entries for restart and shutdown are advisory only until a
  session manager is integrated.
- `native-image-flows` therefore stays open and public rollout stays blocked.
