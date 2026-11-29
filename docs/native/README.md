# Native desktop and ISO evidence (Phase 4 PoC)

This record covers the native-only desktop shell work completed on 2026-11-29.
It is **partial evidence**: the Qt/KF6 shell and signed packages were built and
gate-checked, and a data ISO was produced, but no native ISO was booted and no
native install, rollback or uninstall was exercised. The release gate remains
`blocked` with `release_ready: false`.

## What changed

- `tools/desktop/kaos-session/main.cpp` now provides a panel with launcher,
  clock and notification menus, a settings dialog, session lock/log out/restart
  and shutdown menu entries, a system-tray notification path and the existing
  accessible status label and `Ctrl+Q` shortcut. Restart and shutdown report
  that a real session manager is still required; they are not wired to system
  power management.
- `tools/desktop/kaos-session/po/de.po` and `po/kaos-session.pot` cover the new
  strings. All user-facing text goes through KI18n.
- `tools/build/build-iso.sh` now uses the repository ADR-0002 helper to detect
  real model-weight files instead of rejecting every `*.bin`, and detects El
  Torito/EFI images when present. With no boot image it explicitly warns that
  the output is a data ISO. The boot paths can be overridden with
  `KAOS_ISO_BOOT_IMAGE`, `KAOS_ISO_BOOT_CATALOG` and `KAOS_ISO_EFI_IMAGE`.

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
5. A staged rootfs was extracted from `kaos.wsl`, the five packages were
   installed with `dpkg --force-depends`, the KAOS apt keyring and source
   marker were added, and `tools/build/build-iso.sh` produced a data ISO.
   `xorriso -pvd_info` reports volume ID `KAOS_26041`. No BIOS or EFI boot
   image was present, so the ISO is **not bootable**.

Logs are kept outside git at
`C:\Users\321\AppData\Local\Temp\opencode\native-iso-evidence\`.

## Local artifacts

Large files stay outside git under `dist/native-desktop/`. Exact hashes are
recorded in `docs/release/local-artifacts.json` and verified by
`py tools/ci/local_artifacts.py --require-present` on this host.

```text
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

- No bootable live tree, kernel/initrd, bootloader configuration or Secure
  Boot shim is checked in.
- No native ISO boot, install, ext4 filesystem, rollback or uninstall was
  exercised; this host only provides WSL.
- Native ROCm/GPU behaviour is not validated outside WSL.
- The shell menu entries for restart and shutdown are advisory only until a
  session manager is integrated.
- `native-image-flows` therefore stays open and public rollout stays blocked.
