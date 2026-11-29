# Native desktop and ISO evidence (Phase 4 PoC)

This record covers the native-only desktop shell and live ISO work completed on
2026-11-29. It is **partial evidence**: the Qt/KF6 shell, signed packages and a
bootable live ISO were built, and that ISO was booted under QEMU with TCG to a
live login and an offscreen shell smoke test. No native install, persistent ext4
root, rollback, uninstall or visible desktop session with a session manager was
exercised. The release gate remains `blocked` with `release_ready: false`.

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
  generic kernel, `live-boot`, X11 and a `kaos` user with virtual-terminal and
  serial autologin.
- `tools/build/build-live-iso.sh` assembles the ISO tree: isolinux BIOS boot, a
  FAT EFI image containing signed shim and signed GRUB, kernel/initrd and an
  xz-compressed squashfs of the prepared rootfs.
- `tools/build/verify-live-iso.sh` boots an ISO under QEMU TCG and asserts the
  kernel, live autologin, boot report and shell smoke test in the serial log.
  The live report service powers the guest off after writing, so the log is
  flushed cleanly.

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
   UTC=2026-11-29T21:17:44Z
   7.0.0-44-generic
   841 /usr/bin/kaos-session
   ```

   `tools/build/verify-live-iso.sh` reproduced this result repeatedly with
   `LIVE_ISO_BOOT_VERIFIED=1`.

   This proves the packaged shell process starts inside the booted live image.
   It is **not** a visible desktop session and does not imply a session manager.

Logs are kept outside git at
`C:\Users\321\AppData\Local\Temp\opencode\native-iso-evidence\`.

## Local artifacts

Large files stay outside git under `dist/native-desktop/`. Exact hashes are
recorded in `docs/release/local-artifacts.json` and verified by
`py tools/ci/local_artifacts.py --require-present` on this host.

```text
1c23c651f814f6122511b18722ad5fd9a87a61c34a5a4362f171899aa32c1fcd  dist/native-desktop/kaos-26.04.1-live-test.iso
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

- No native install, persistent ext4 root, rollback or uninstall was exercised.
- No visible desktop and no real session manager; `kaos-session` is only
  smoke-tested offscreen inside the booted live image.
- Secure Boot was not verified on physical firmware. The signed shim/GRUB chain
  is present in the EFI image but has not been validated against a real trust
  store.
- Native ROCm/GPU behaviour is not validated outside WSL.
- The shell menu entries for restart and shutdown are advisory only until a
  session manager is integrated.
- `native-image-flows` therefore stays open and public rollout stays blocked.
