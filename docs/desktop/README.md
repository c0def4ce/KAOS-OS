# KAOS Desktop licensing and session contract (Phase 3 PoC)

## Licensing

[ADR-0007](../adr/0007-desktop-licensing.md) records the decision: Qt
Community Edition under LGPL-3.0 only, first-party shell source under
LGPL-3.0-or-later, LGPL/MIT KDE Frameworks, and no GPL-only Plasma/KWin
source in the KAOS shell package. Commercial Qt and Community Qt must not be
mixed in one build.

`licenses.json` is the component manifest for the release gate in
`kaos/desktop/licensing.py`. Run `kaos desktop licenses` to check it. The
gate rejects missing SPDX identifiers and GPL/AGPL-only entries. It does not
replace a legal review of the final dependency set.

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
individual apps launch as single Linux windows. The native adapter permits
the full KAOS Qt session, subject to the ADR-0007 gate.

`kaos desktop apps` lists the catalog; `kaos desktop launch` is a dry run
unless `--execute` is passed. Launch plans reject malformed argv and check the
ADR-0007 gate for the native shell. Execution additionally requires a
resolvable executable; the native full session stays blocked until the package
manifest is release-ready and its package is signed.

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
