# ADR-0007: Desktop toolkit licensing posture

- Status: Accepted
- Date: 2026-11-29
- Related: ADR-0001 (WSL desktop scope), `KAOS.txt` sections 6 and 14

## Context

`KAOS.txt` section 6 specifies a custom Qt-based shell using KDE Frameworks
for the native target, and notes that licensing must be reviewed before any
closed-source distribution. Qt is dual-licensed: Qt Community Edition is
offered under LGPL/GPL terms, while Commercial Qt is required for a
proprietary product; Qt states that the two cannot be mixed in the same
application or device project. KDE Frameworks are described by KDE as using
flexible LGPL or MIT licensing. KDE's licensing policy requires KDE Platform
libraries with a public API to be LGPL-compatible (LGPL-2.1-only OR
LGPL-3.0-only OR LicenseRef-KDE-Accepted-LGPL, with MIT/BSD/X11 alternatives),
while other KDE source files may be GPL-licensed. KDE also notes that Qt is
LGPL 3 only, so Qt code must not be copied into LGPL-2.1-only KDE Platform
code.

The KAOS shell needs a single licensing posture that can be applied to the
whole shell package before any ISO is published.

## Decision

1. Use **Qt Community Edition under LGPL-3.0 only** for the KAOS shell.
   Link it as an unmodified dynamic library so users can relink it.
2. Publish the KAOS shell source under **LGPL-3.0-or-later**. `KAOS.txt` and
   the shell package include the licence, source location and build steps.
3. Use only **KDE Frameworks whose SPDX expression permits LGPL-3.0 or MIT**
   (for example KConfig, KI18n, KWindowSystem and Breeze Icons). Record the
   SPDX identifier and version of every Framework in `docs/desktop/licenses.json`.
4. **Do not copy Qt source into KDE Platform or KAOS code.** Do not include
   GPL-only Plasma/KWin source in the KAOS shell package. Reuse those
   components through their public APIs only, and only when their licence
   permits the chosen posture.
5. Do not mix Commercial Qt and Qt Community Edition in one KAOS build. If
   a proprietary distribution is ever required, write a new ADR before
   changing the toolkit.
6. A per-package SPDX audit is a release gate: the build fails if any
   dependency has no SPDX identifier or is GPL-only.

## Consequences

- KAOS shell source must remain available and relinkable; this is acceptable
  because the shell is infrastructure, not a proprietary product.
- The shell cannot consume GPL-only Plasma internals. `KAOS.txt` already
  defers a KWin/Plasma fork, which is consistent with this decision.
- Toolchain and packaging work must record SPDX metadata for every native
  package in the ISO.
- This ADR is engineering policy, not legal advice; a lawyer must review the
  final dependency set before public distribution.

## Validation criteria

- `docs/desktop/licenses.json` lists every shell dependency with a valid
  SPDX expression, and CI rejects missing or GPL-only entries.
- `docs/desktop/packages.json` maps every catalogued app to one package whose
  component and SPDX choice are present in the component manifest. A native
  full session cannot be declared as a WSL package.
- `release_ready` is true only when every package is signed; native shell
  execution fails closed until then.
- The native image build log confirms Qt is linked dynamically from the
  Community Edition and that no GPL-only Plasma/KWin source is packaged.
- The published shell repository provides source and build instructions.

## PoC record (2026-11-29)

- `kaos desktop licenses` and `kaos desktop validate` pass against the shipped
  manifests. `kaos desktop packages` reports five planned packages and
  `release_ready: no`.
- `kaos desktop launch --id kaos-session --adapter native` produces a valid
  dry-run plan after the ADR-0007 SPDX check. With `--execute`, the gate fails
  because the package is unsigned. This was smoke-tested in WSL with a local
  fake executable.
- `tools/ci/validate.py` includes the `desktop-manifest` check. No Qt, KDE or
  ISO packages were downloaded or built for this PoC.

## References

- https://www.qt.io/development/qt-framework/qt-licensing
- https://www.qt.io/download-open-source
- https://develop.kde.org/products/frameworks/
- https://community.kde.org/Policies/Licensing_Policy
