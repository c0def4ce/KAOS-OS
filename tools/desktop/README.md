# Minimal KAOS desktop package build

`build-desktop.sh` builds the Phase 3 desktop PoC packages from checked-in
sources. It does not download Qt, KDE or Plasma source, and it does not build a
native ISO. The Qt/KDE libraries are supplied by the Ubuntu 26.04 packages and
are linked dynamically, consistent with ADR-0007.

## Requirements

```bash
sudo apt-get install -y build-essential cmake qt6-base-dev \
  libkf6config-dev libkf6i18n-dev libkf6windowsystem-dev \
  kf6-breeze-icon-theme dpkg-dev apt-utils gnupg curl findutils gettext
```

`qt6-base-dev` supplies the Qt D-Bus development headers used for logind
session actions; `libqt6dbus6` is declared as a runtime dependency of the
built `kaos-session` package. `gettext` supplies `msgfmt`; if it is absent the
build still succeeds but ships no translated catalogues.

## Build and sign

```bash
export GNUPGHOME="$PWD/.gnupg-desktop"
mkdir -p "$GNUPGHOME" && chmod 700 "$GNUPGHOME"
gpg --batch --yes --pinentry-mode loopback --passphrase '' \
  --quick-generate-key 'KAOS Desktop <desktop@kaos.invalid>' ed25519 sign never

./tools/desktop/build-desktop.sh /tmp/kaos-desktop-artifacts \
  'KAOS Desktop <desktop@kaos.invalid>'
```

Outputs:

| Path | Purpose |
|---|---|
| `/tmp/kaos-desktop-artifacts/debs/*.deb` | Five unsigned source-built `.deb` files. |
| `/tmp/kaos-desktop-artifacts/repo/` | GPG-signed apt repository built by `tools/packaging/build-apt-repo.sh`. |
| `repo/dists/resolute/InRelease` | Clearsigned metadata used by apt clients. |
| `repo/kaos-archive-keyring.gpg` | Public keyring for apt clients. |

Run without a signing key to build only the `.deb` files.

## Packages

| Package | Content |
|---|---|
| `kaos-session` | Minimal Qt 6 Widgets window using KConfig and KI18n, linked against KF6 WindowSystem; lock/log out/restart/shutdown go through logind D-Bus. |
| `kaos-settings` | Helper that prints the KConfig session settings. |
| `kaos-ai-chat` | Helper that checks the loopback KAOS AI endpoint. |
| `kaos-terminal` | Helper that starts a shell with the WSL terminal note. |
| `kaos-files` | Helper that lists the managed shared directory. |

Each package includes a short machine-readable copyright notice declaring
LGPL-3.0-or-later first-party code and LGPL Qt/KF6 dependencies. The packages
do not include GPL-only Plasma or KWin source and do not mix commercial Qt into
the Community build.

## Accessibility and localisation

`kaos-session` exposes accessible names and descriptions on its central label,
uses a normal main-window layout with a status bar, and supports `Ctrl+Q` to
exit. The shell also provides a panel with launcher, clock and notification
menus, a settings dialog backed by `KSharedConfig`, tray notifications and
session lock/log out/restart/shutdown entries. All four privileged actions now
call `org.freedesktop.login1.Manager` on the system bus (`Lock`,
`TerminateSession`, `Reboot` and `PowerOff`); a missing bus, an invalid manager
or a rejected call is reported in the status bar and tray instead of being
silently ignored. Calls use `callWithArgumentList` to preserve logind's exact
signatures (none, one session id, or one boolean). `Log out` requires
`XDG_SESSION_ID` from a logind session. `kaos-session --print-session-actions`
prints the mapping for headless checks,
and `tools/ci/validate.py` enforces it via `desktop-session-actions`. This is
wiring only: no reboot, shutdown or session termination was executed in a real
session during this PoC. All user-facing strings go through KI18n. Translation
sources live in `kaos-session/po/`; CMake compiles them with `msgfmt` and
installs the resulting gettext catalogues under
`share/locale/<lang>/LC_MESSAGES/kaos-session.mo`. `kaos-session --print-status`
prints the localized default greeting and exits, which makes locale selection
testable without a display. The CI harness checks the accessibility markers and
translation catalogue via `desktop-a11y`.

## PoC record (2026-11-29)

In `kaos-build`, the five packages were built from this tree with Qt 6.10.2 and
KDE Frameworks 6.24.0, published to a signed apt repository with EDDSA key
`7AE87465E99B391953B81FE0896B3EA7D5161CE4`, installed through that repository,
and accepted by `kaos desktop packages` when the manifest was temporarily
marked with `status: signed`. The Qt session stayed alive under
`QT_QPA_PLATFORM=offscreen` until the test timeout. Version 0.1.1 was then
built and published in a second signed repository. All five packages were
upgraded to 0.1.1 and exactly rolled back to 0.1.0 with
`apt --allow-downgrades`; `apt purge` removed them while retaining a marker in
`~/.config/kaossessionrc`, after which the signed 0.1.1 packages were
reinstalled. The shipped `docs/desktop/packages.json` remains
`release_ready: false`; no native ISO was booted. Version 0.1.2 then
added accessibility markers, a Ctrl+Q shortcut and the German catalogue; the
signed packages were reinstalled, `--print-status` returned the localized
greeting, and the offscreen session still ran until timeout. Version 0.1.2 was
rebuilt with the panel, launcher, notification, settings and session menus, then
signed with `7A4B33AB11EE13763CC6E5B40F93EBE0C8CD7775`, gate-checked offscreen
and staged into a non-bootable data ISO. See `docs/native/README.md`. Version
0.1.3 then wired the session menu to logind D-Bus, added `Qt6::DBus` and the
`libqt6dbus6` runtime dependency, and updated the German catalogue. Its
`--print-session-actions` output was checked in `kaos-build`, the offscreen
event loop stayed alive until timeout, and the signed packages were restaged
into new bootable live ISOs. No privileged logind action was invoked.
