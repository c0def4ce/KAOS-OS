# ADR-0009: Upstream Plasma binary channel

- Status: Accepted
- Date: 2026-11-30
- Supersedes: ADR-0007 (partial: first-party shell source posture is unchanged)
- Related: ADR-0001, ADR-0007, ADR-0008, ADR-0010, `KAOS.txt` sections 6 and 14

## Context

ADR-0007 chose LGPL-3.0-only Qt Community Edition and excluded GPL-only
Plasma/KWin *source* from first-party KAOS shell packages. That remains the
correct rule for KAOS-authored code. It does not answer a separate question:
may a native KAOS image ship unmodified, signed upstream Plasma/KWin/SDDM
binaries obtained from the Ubuntu archive?

KDE Plasma and KWin are normally distributed as LGPL/GPL free software. The
KAOS native target can consume them as ordinary distribution binaries without
copying their source into KAOS packages or mixing commercial and community Qt.
Doing so gives users a more capable Ubuntu derivative while keeping the
first-party shell licence posture intact.

## Decision

1. ADR-0007 continues to govern **first-party KAOS source** and the existing
   Qt/KF6 `kaos-session` package. No Plasma/KWin source is copied into KAOS
   code.
2. Native images may install **unmodified upstream Plasma, KWin and SDDM
   binary packages** from the GPG-signed Ubuntu archive. These are recorded in
   `docs/desktop/licenses.json` with `distribution: upstream-binary`,
   `policy: ADR-0009` and `adapters: ["native"]`.
3. Upstream binary components may use their upstream SPDX expressions even when
   those expressions are GPL-only. The SPDX expression must be recorded; an
   empty or malformed identifier is still rejected.
4. The channel is native-only. WSL continues to use app-level WSLg integration
   under ADR-0001 and receives no compositor or display manager.
5. `plasma-desktop`, `plasma-workspace-wayland`, `kwin-x11` and `sddm` are
   declared in the shared common baseline with `policy: ADR-0009`. The stable
   plane also declares `breeze-gtk-theme` and `kde-config-gtk-style` as
   native-only upstream inputs. A native Plasma pilot is required before any
   package can be marked signed or release-ready; the local x11 pilot is
   recorded but the Wayland acceptance criteria remain open and the packages
   remain declared, not signed.
6. A per-component gate distinguishes ADR-0007 first-party/framework entries
   from ADR-0009 upstream binary entries. CI rejects an upstream binary entry
   that is not native-only or that drifts from the declared SPDX expression.

## Consequences

### Positive

- Keeps the proven KAOS shell licence posture unchanged.
- Avoids maintaining a Plasma fork or vendoring GPL-only source.
- Uses the signed Ubuntu trust root already consumed by KAOS builds.
- Gives the native target a credible path to a real desktop session.

### Negative

- Native images gain GPL-licensed system components; redistributors must honour
  those upstream licences.
- A full session adds SDDM, compositor and graphics-stack validation work.
- Plasma is not available in WSL under this decision.

### Neutral

- Users may still install third-party applications through their own channels.
- The existing Qt/KF6 `kaos-session` remains the shipped validated shell until
  the Plasma option is fully validated and packaged.

## Validation criteria

- `docs/desktop/licenses.json` contains ADR-0009 entries only for native,
  unmodified upstream binary components with valid SPDX identifiers.
- `docs/desktop/packages.json` maps `kaos-plasma-session` to the KDE Plasma
  component with native-only adapters.
- `tools/ci/validate.py` rejects ADR-0009 entries on WSL and rejects GPL-only
  first-party components under ADR-0007.
- A native image installs the declared Plasma packages from the signed archive
  and boots to a graphical session before any release-ready flag is set.

## PoC record (2026-11-30)

- Manifest, package catalog and CI gates were updated. No Plasma source was
  vendored and no Plasma binary was downloaded or booted in this ADR patch.
- A follow-up local pilot installed and booted unmodified upstream Plasma,
  KWin and SDDM from the signed Ubuntu archive and captured a nonblank
  framebuffer. No KAOS Plasma package was built or signed.
- The stable plane's four inputs were later declared native-only in the common
  baseline and CI-checked for coverage and adapter scope. The validated pilot
  remains x11-only; no Wayland session was booted.
