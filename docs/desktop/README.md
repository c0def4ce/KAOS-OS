# KAOS Desktop licensing and session contract (Phase 3 PoC)

## Licensing

[ADR-0007](../adr/0007-desktop-licensing.md) records the first-party source
decision: Qt Community Edition under LGPL-3.0 only, first-party shell source
under LGPL-3.0-or-later, LGPL/MIT KDE Frameworks, and no GPL-only Plasma/KWin
source in the KAOS shell package. Commercial Qt and Community Qt must not be
mixed in one build. [ADR-0009](../adr/0009-upstream-plasma-binaries.md)
partially supersedes that boundary for native images only: unmodified upstream
Plasma, KWin and SDDM binaries may come from the signed Ubuntu archive under
their own SPDX terms. ADR-0007 still governs KAOS-authored source.

`licenses.json` is the component manifest for the release gate in
`kaos/desktop/licensing.py`. Run `kaos desktop licenses` to check it. The gate
rejects missing SPDX identifiers and GPL/AGPL-only first-party entries. Entries
marked `policy: ADR-0009`, `distribution: upstream-binary` and
`adapters: ["native"]` may carry upstream GPL terms; the gate rejects them if
they are not native-only or if their SPDX expression is empty. The gate does
not replace a legal review of the final dependency set.

`packages.json` is the package manifest checked by
`kaos/desktop/packaging.py`. It maps every app in `kaos/desktop/apps.json` to
one package, records the allowed adapters and package status, and cross-checks
the declared component and SPDX choice against `licenses.json`. A full desktop
session cannot be declared as a WSL package. `release_ready` may only be true
when every package is signed. Run `kaos desktop packages` to inspect it and
`kaos desktop validate` for both gates. The shipped PoC is structurally valid
but not release-ready; no packages are built or downloaded here.

Verified sources consulted:

- Qt licensing overview: https://www.qt.io/development/qt-framework/qt-licensing
- Qt Community Edition: https://www.qt.io/download-open-source
- KDE Frameworks (83 libraries, LGPL or MIT): https://develop.kde.org/products/frameworks/
- KDE licensing policy: https://community.kde.org/Policies/Licensing_Policy

## Session contract

ADR-0001 limits WSL to app-level WSLg integration. `kaos/desktop/session.py`
therefore refuses to plan a full shell session on the WSL adapter, while
individual apps launch as single Linux windows. [ADR-0010](../adr/0010-native-plasma-session.md)
partially supersedes the native side of that decision: the native adapter keeps
the validated Qt/KF6 `kaos-session` and also catalogues a planned, native-only
`kaos-plasma-session` built from unmodified upstream binaries.

`kaos desktop apps` lists the catalog; `kaos desktop launch` is a dry run
unless `--execute` is passed. Launch plans reject malformed argv and check the
ADR-0007/ADR-0009 gate for native full sessions. Execution additionally
requires a resolvable executable; every native full session stays blocked until
the package manifest is release-ready and its package is signed.

PoC record (2026-11-29): in WSL, `kaos desktop validate` passed structurally,
a native `kaos-session` dry run produced a valid plan, and `--execute` failed
with an actionable unsigned-package error. Minimal KAOS packages were later
built from `tools/desktop/`, published to a GPG-signed apt repository, installed
in WSL, and accepted by `kaos desktop packages` when the manifest was
temporarily marked with signed statuses. The Qt/KF6 session ran offscreen, and
a tampered copy of the repository was rejected by apt with a hash-sum mismatch.
Version 0.1.2 added accessible labels/descriptions, a Ctrl+Q shortcut and a
German gettext catalogue; `--print-status` returned the localized greeting under
`de_DE.UTF-8`. Version 0.1.3 added logind D-Bus session actions and was rebuilt
into signed packages, a signed repository and bootable live/desktop ISO evidence.
The package manifest keeps `release_ready: false` for per-app execution gating;
the overall release gate is separately unblocked for v1.0.0.

PoC record (2026-11-30): ADR-0009 and ADR-0010 were added without editing the
accepted ADRs they supersede. The component manifest gained native-only
upstream binary entries for KDE Plasma, KWin and SDDM; the app catalog and
package manifest gained a planned native-only `kaos-plasma-session`; the common
baseline declared `plasma-desktop`, `plasma-workspace-wayland`, `kwin-x11` and
`sddm` for native images only, with `breeze-gtk-theme` and
`kde-config-gtk-style` declared native-only for the stable plane. CI rejects
ADR-0009 drift on WSL and GPL-only first-party entries. No
Plasma source was vendored. A local-only pilot installed unmodified upstream
Plasma/KWin/SDDM from the signed Ubuntu archive, booted SDDM x11 autologin on
Xvfb with KWin and plasmashell, and captured a nonblank 800x600 framebuffer.
`kaos-plasma-session` remains planned/failure-closed and no KAOS Plasma package
was built or signed.
