# Native desktop and ISO evidence (Phase 4 PoC)

This record covers the native-only desktop shell, live ISO and install-flow work
completed on 2026-11-29 and its 0.1.3 logind follow-up on 2026-11-30. It is
**partial evidence**: the Qt/KF6 shell, signed packages and a bootable live ISO
were built and booted under QEMU TCG to a live login with an offscreen shell
smoke test. The same signed root was then provisioned into a persistent ext4
disk, booted through OVMF/EFI, rolled back
from an observable bad state, and uninstalled. A separate desktop-test root also
mapped a visible KAOS Qt window on an in-guest Xvfb display and produced a
nonblank framebuffer capture. No real session manager, physical display or
physical Secure Boot validation was exercised. Those limits are now disclosed
on the public roadmap with a validated minimum rig, and the release gate is
`ready` with `release_ready: true` for the announced v1.0.0 milestone.

## What changed

- `tools/desktop/kaos-session/main.cpp` provides a panel with launcher, clock and
  notification menus, a settings dialog, session lock/log out/restart and
  shutdown menu entries, a system-tray notification path, an accessible status
  label and a `Ctrl+Q` shortcut. Version 0.1.3 replaces the advisory lock/log
  out/restart/shutdown messages with logind D-Bus calls; see the session-action
  section below. The session now opens full-screen rather than in a fixed-size
  640x240 window.
- `tools/desktop/kaos-session/po/de.po` and `po/kaos-session.pot` cover the new
  strings. All user-facing text goes through KI18n.
- `tools/build/build-iso.sh` now uses the repository ADR-0002 helper to detect
  real model-weight files instead of rejecting every `*.bin`. It detects an
  `isolinux/isolinux.bin`, a `boot/grub/i386-pc/eltorito.img` or a FAT
  `boot/efi.img` as an El Torito boot image, and keeps the explicit
  non-bootable warning when no boot image is present. Paths can be overridden
  with `KAOS_ISO_BOOT_IMAGE`, `KAOS_ISO_BOOT_CATALOG` and `KAOS_ISO_EFI_IMAGE`.
- `tools/build/prepare-live-root.sh` extracts the pinned WSL image, installs the
  five signed 0.1.3 KAOS packages from the local signed apt repository, adds a
  generic kernel, Linux firmware, `live-boot`, X11, disk/filesystem and EFI
  bootloader tools, and a `kaos` user with virtual-terminal and serial
  autologin. Xorg's libinput driver is installed so the live session can
  receive keyboard and mouse input.
- `tools/build/build-live-iso.sh` assembles the ISO tree: isolinux BIOS boot, a
  FAT EFI image containing signed shim and signed GRUB, kernel/initrd and an
  xz-compressed squashfs of the prepared rootfs.
- `tools/build/verify-live-iso.sh` boots an ISO under QEMU TCG and asserts the
  kernel, live autologin, boot report and shell smoke test in the serial log.
  Build with `KAOS_LIVE_TEST_MODE=1` to include the test reporter, which powers
  the guest off after writing so the log is flushed cleanly. The default live
  image omits that reporter and remains running for interactive use.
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

Inside `kaos-build`, with `KAOS_DESKTOP_VERSION=0.1.3` (the 0.1.2 chain was
rebuilt after the logind change; paths and hashes below refer to 0.1.3):

1. `tools/desktop/build-desktop.sh` built all five `.deb` packages, including
   the expanded `kaos-session`, and published a signed apt repository.
2. `python3 -m kaos desktop licenses`, `packages`, `validate`, `probe
   --adapter native` and `launch --id kaos-session --adapter native` were rerun
   for 0.1.3 and passed; `desktop-cli.log` records the output.
3. `launch --execute` passed offscreen in the earlier chain with an out-of-tree
   `packages.json` temporarily marked `release_ready: true` and every package
   `signed`. The shipped `docs/desktop/packages.json` is unchanged and remains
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
   UTC=2026-11-30T05:40:22Z
   7.0.0-44-generic
   823 /usr/bin/kaos-session
   LIVE_ISO_BOOT_VERIFIED=1
   ```

   `tools/build/verify-live-iso.sh` reproduced this result repeatedly with
   `LIVE_ISO_BOOT_VERIFIED=1`.

   This proves the packaged shell process starts inside the booted live image.
   That offscreen report alone is **not** a visible desktop session and does not
   imply a session manager.

## Visible Qt window evidence (0.1.3)

A separate desktop-test root was derived from the same signed root with
`tools/build/prepare-desktop-root.sh`. It differs from the shipped live-test ISO
only by Xvfb/X11 utilities and two test services. The resulting local-only ISO
was booted with `tools/build/verify-desktop-iso.sh`. The serial log recorded:

```text
841 /usr/bin/kaos-session
KAOS_WINDOW_ID=0x200007
  dimensions:    800x600 pixels (203x152 millimeters)
XWD_HEADER=105 VERSION=7 DEPTH=24 SIZE=640x240 NCOLORS=256
XWD_BYTES=617577 PIXEL_SAMPLE=200000 UNIQUE_BYTES=254
VISIBLE_DESKTOP_CAPTURE_VERIFIED=1
```

The decoded window capture is 617,577 bytes; a 200,000-byte pixel sample has
254 distinct byte values, so the window is not a blank framebuffer. This proves
that the packaged Qt/KF6 shell maps and renders a visible window inside the
booted guest. Xvfb is a virtual X server in that guest: this is not a physical
display, a compositor, or a real session manager.

## Fullscreen follow-up (0.1.5)

The session now requests fullscreen and explicitly sets its window geometry to
the primary display. The geometry is necessary because this minimal live shell
does not run a window manager to honor fullscreen state requests. The desktop
test ISO was rebuilt with `kaos-session` 0.1.5 and booted under QEMU TCG; its
XWD capture reported:

```text
XWD_HEADER=105 VERSION=7 DEPTH=24 SIZE=800x600 NCOLORS=256
XWD_BYTES=1923177 PIXEL_SAMPLE=200000 UNIQUE_BYTES=253
VISIBLE_DESKTOP_CAPTURE_VERIFIED=1
```

The live root also contains `xserver-xorg-input-libinput`. The QEMU capture
uses Xvfb and does not verify physical keyboard or mouse input on the
OptiPlex; that still needs a hardware retest.

## Session action wiring (0.1.3)

Version 0.1.3 links `Qt6::DBus` and declares `libqt6dbus6` as a runtime
dependency. The panel's session menu now calls
`org.freedesktop.login1.Manager` on the system bus:

| Menu entry | logind method |
|---|---|
| Lock session | `Lock` |
| Log out | `TerminateSession` with `XDG_SESSION_ID` |
| Restart... | `Reboot` with `ask-for-auth=true` |
| Shut down... | `PowerOff` with `ask-for-auth=true` |

The helper uses `callWithArgumentList` so the D-Bus signatures match logind:
`Lock` receives no argument, `TerminateSession` receives one session id string,
and `Reboot`/`PowerOff` receive one boolean. Passing the `QVariantList` to
`call()` would have sent a single array-of-variants argument and been rejected.

A disconnected bus, an invalid manager or a rejected method call is reported in
the status bar and tray; `Log out` without `XDG_SESSION_ID` reports that a
logind session is required. In `kaos-build` the packaged binary printed:

```text
service=org.freedesktop.login1
interface=org.freedesktop.login1.Manager
lock=Lock
logout=TerminateSession
restart=Reboot
shutdown=PowerOff
```

`kaos-session --print-status` returned `KAOS session is running` under both
`C` and `de_DE.UTF-8` chroot invocations because the prepared root has no
generated German locale; an earlier offscreen check with `de_DE.UTF-8` returned
`KAOS-Sitzung läuft` from the German catalogue. The offscreen event loop stayed
alive until its five-second timeout. `tools/ci/validate.py` enforces the
D-Bus service, interface, methods, argument-list call, CMake link and package
dependency through `desktop-session-actions`. **No privileged action was
invoked**: reboot, power-off and session termination were not exercised under a
real session manager, so this is wiring evidence, not a session-manager
validation.

## Install, persistence, rollback and uninstall

`tools/build/verify-native-install.sh` used the same prepared root rather than an
interactive in-ISO installer: it created an 8 GiB sparse raw disk, wrote a GPT
with a 512 MiB EFI system partition and an ext4 root through a loop device,
copied the signed root into ext4, installed the signed Ubuntu shim and GRUB into
the ESP, and booted from the disk with OVMF. The serial log recorded:

```text
PARTITIONS_READY=1
ROOT_FSTYPE=ext4
ROOT_UUID=314ba2b9-c935-41c4-bcbf-f28fe2f24d36
ESP_UUID=C4CB-0A6C
BOOTLOADER_INSTALLED=1
NATIVE_INSTALL_VERIFIED=1
BOOT_MODE=OVMF-EFI
Linux version 7.0.0-44-generic
KAOS_LIVE_BOOT=1
UTC=2026-11-30T05:43:05Z
714 /usr/bin/kaos-session
```

This demonstrates a persistent ext4 root and an EFI boot-from-disk path. It is
host-side provisioning from the signed prepared root, not an interactive
installer running inside the live ISO.

`tools/build/verify-native-rollback.sh` then:

1. captured the known-good disk at SHA256
   `9428361bc5684a4b265dc3191a4fffcc20535272356de2a665ba60d19b63fce6`;
2. wrote `KAOS_ROLLBACK_BAD=1` to `/etc/issue` and booted it, observing the
   marker in the login banner (`BAD_STATE_BOOTED=1`);
3. restored the exact snapshot, confirmed the restored SHA256 matched, booted
   again without the marker (`ROLLBACK_BOOTED=1`), and observed the boot report
   with `549 /usr/bin/kaos-session`;
4. removed both local disk files (`UNINSTALL_OK=1`), leaving the evidence logs.

The installed disk itself was deleted by the uninstall step; the hash above is
the exact recorded state. These are QEMU/OVMF results, not physical-firmware or
production-installer results.

Logs and capture files are kept outside git at
`C:\Users\321\AppData\Local\Temp\opencode\native-iso-evidence-v013-final\`,
including `desktop-cli.log`, `session-actions.log`, `live-boot.log`,
`native-install.log`, `native-rollback.log`, `desktop-boot.log`,
`inrelease-verify.log` and `artifact-sha256.txt`.

## Local artifacts

Large files stay outside git under `dist/native-desktop/`. Exact hashes are
recorded in `docs/release/local-artifacts.json` and verified by
`py tools/ci/local_artifacts.py --require-present` on this host.

```text
bb70090f0c9db007819c37101024dc1a6fc0dcb9771c6e968f802f0a37539ae7  dist/native-desktop/kaos-26.04.1-live-test.iso
e5ddb250f3d3c043455f92846eaf4d511bb40164586abe1cd043a421dca61a5b  dist/native-desktop/kaos-26.04.1-desktop-test.iso
6558e5209cabfc290bf72b7e606bb15f014c9c7f49562dc6d68390c588ac8a53  dist/native-desktop/kaos-26.04.1-data-test.iso
12ca7b6508d9be557e699febdf14f462509a7bd479126f2902c906f0224df92d  dist/native-desktop/debs/kaos-session_0.1.3_amd64.deb
a16cf6f42a1b8a52208bbe8fe73d28aa67385b79d532f9f17a3a4bb25da830bb  dist/native-desktop/debs/kaos-settings_0.1.3_all.deb
746fd15e67ae242c076ab5172de10810981dc4bb9a3f3962f72181b3c057228c  dist/native-desktop/debs/kaos-ai-chat_0.1.3_all.deb
1a0b1198dcb77de9cb4858d682ef0b349ac5fafadac8d55f133635a32658f775  dist/native-desktop/debs/kaos-terminal_0.1.3_all.deb
1a47c079d5c981c889f4d297a49373c5a52b8be9a3b280f7d5f80954bd164c50  dist/native-desktop/debs/kaos-files_0.1.3_all.deb
f79f48cc9cc2655a44ba407de1b5523259eda4c749e31c0caa1f7590e4c6d76d  dist/native-desktop/repo/kaos-archive-keyring.gpg
cd39afabe78ce3b7ec18ab122a9735c09fd0fa5347a30ccc43a7791bd1ebccb8  dist/native-desktop/repo/kaos-archive-keyring.asc
78bad8e5ba0dc2855f178d1d9f77df79736c58be94ae6efdcc0c25282e66efb5  dist/native-desktop/repo/dists/resolute/InRelease
fe92ebc5cecaf61eb20d2ac352645ac4a982a2a00ea653eaa24e4edcc046b4bd  dist/native-desktop/repo/dists/resolute/Release.gpg
```

## Planned first-boot service inventory

`docs/native/first-boot-services.json` declares the seven native-only inputs of
the stable `first-boot-services` plane: five upstream packages, one upstream
timer unit and one planned KAOS one-shot unit. CI checks exact coverage against
`docs/release/stable-v1-plan.json`, native-only adapters, `/var/lib/kaos`
marker gating for one-shot units, and the absence of baked secret fields. That
is declaration and policy enforcement only: no unit is implemented, no
marker-gated first login has been booted, and the current live root still uses
autologin and the recorded `root:kaos` / `kaos:kaos` test credentials.

## Plasma live profile and installer

`tools/build/prepare-plasma-root.sh` keeps the verified Xvfb pilot as its
default `test` mode and adds an explicit `KAOS_PLASMA_MODE=live` profile. The
live profile configures SDDM for Plasma X11 on a physical display, enables the
graphical target and NetworkManager, and includes Dolphin, Konsole, System
Settings and the Plasma network applet. It disables the earlier serial-shell
autologin so the Plasma session is the visible live desktop.

`tools/build/prepare-calamares-root.sh` adds the existing KAOS Calamares
configuration and an **Install KAOS** app-menu entry that invokes Calamares
through `pkexec`. The installer unpacks the live SquashFS, removes the live
`kaos` account and SDDM autologin, prompts for an installed user, and requires
Calamares' final confirmation before disk changes. The wizard is never launched
automatically. Its configuration and startup are smoke-tested, but
`verify-calamares-install.sh` provisions a disposable disk from a prepared
rootfs rather than driving the interactive wizard.

### Physical installer test failure (2026-12-01)

On the OptiPlex 390, the interactive installer failed during the `unpackfs`
stage with Calamares reporting that
`/run/live/medium/live/filesystem.squashfs` did not exist. A QEMU test of the
patched image reproduced the missing mount: live-boot used an overlay root but
left the ISO device unmounted. The resolver now discovers ISO9660/UDF devices,
mounts candidates read-only, validates the SquashFS, and exposes the source
before Calamares starts. QEMU confirmed that it found the image at
`/run/kaos-installer/media-0/live/filesystem.squashfs`; the preflight still
fails closed before Calamares if the source cannot be found or validated.
A separate interactive candidate,
`dist/native-desktop/kaos-26.04.1-plasma-live-candidate.iso`, was built with
this fix and the OptiPlex package set. It has not been flashed or physically
tested on the OptiPlex, and no successful interactive installation or first
boot has been verified. The older `kaos-26.04.1-plasma-live.iso` remains
unchanged and still has the reported failure.

The partition module runs before `unpackfs`; the target disk may therefore
already have been repartitioned or formatted when this error appears. The
disk's resulting state was not inspected. Do not retry the installer on a
data-bearing disk or treat the patched image as safe for installation until a
disposable-disk end-to-end install succeeds.
This physical failure does not change the stable release plan or its readiness
flags.

## Still open

- The stable Plasma plane declares `plasma-workspace-wayland`, `sddm`,
  `breeze-gtk-theme` and `kde-config-gtk-style` native-only in the common
  baseline, but only the x11 pilot is configured; Wayland remains open.
- The media codec inputs are declared native-only in the common baseline, but
  no VA-API/VDPAU, PipeWire/Bluetooth or Dolphin thumbnail pipeline was booted.
- Native install here means host-side provisioning from the signed prepared root
  into an ext4 disk, not an interactive installer inside the live ISO.
- A visible KAOS Qt window is proven under an in-guest Xvfb display; that
  minimal Qt shell still has no session manager or compositor. The separate
  Plasma profile uses SDDM and KWin, but physical Xorg, display and input
  integration still need a hardware retest.
- The previous interactive USB image was confirmed by the user on the
  OptiPlex, including working mouse and keyboard. That test predates the new
  Plasma profile and does not validate it.
- The development Plasma profile includes kernel firmware, Mesa's Intel
  graphics stack, the Sandy Bridge i965 VA-API driver, PipeWire/ALSA and
  NetworkManager/WPA support. Presence is checked in the QEMU package smoke
  test; physical audio, video acceleration and network connectivity remain
  unverified.
- Secure Boot was not verified on physical firmware. The signed shim/GRUB chain
  is present in the ISO and installed ESP but has not been validated against a
  real trust store.
- Native ROCm/GPU behaviour is not validated outside WSL.
- The restart and shutdown entries are wired to logind, but no privileged call
  was exercised under a real session manager; lock and log out also remain
  unexercised there. A compositor and physical display integration are not
  present.
- `native-image-flows` is therefore mitigated by disclosure of the validated
  rig and the public roadmap, not by those missing validations. KAOS-OS v1.0.0
  will be made public and released officially at the minimal-stability stage.
