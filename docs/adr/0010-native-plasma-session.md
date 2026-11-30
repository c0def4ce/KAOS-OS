# ADR-0010: Native Plasma session scope

- Status: Accepted
- Date: 2026-11-30
- Supersedes: ADR-0001 (partial: WSL remains app-level; native full sessions are expanded)
- Related: ADR-0001, ADR-0009

## Context

ADR-0001 fixed WSL to app-level WSLg integration and described the full KAOS
shell as native-only. That WSL decision remains valid: WSLg does not provide a
compositor, display manager or full desktop lifecycle. The native target,
however, now has a signed package baseline and a licensed upstream binary
channel under ADR-0009, so it can support a second full-session option without
changing the WSL contract.

The current validated native shell is the custom Qt/KF6 `kaos-session` running
on Xvfb in the test ISO. Users expect a more complete Ubuntu-derivative desktop;
KDE Plasma is the next planned target, not a validated shipped replacement. A
local pilot now records SDDM/KWin startup and a nonblank framebuffer, but the
session remains planned/failure-closed until the full action matrix passes.

## Decision

1. WSL remains app-level only. No Plasma session, KWin, SDDM, RDP, VNC or
   external X server is added to the WSL profile in this decision.
2. Native images may offer two full-session options:
   - `kaos-session`: the validated Qt/KF6 shell (ADR-0007).
   - `kaos-plasma-session`: a planned session assembled from unmodified signed
     upstream Plasma binaries (ADR-0009).
3. `kaos-plasma-session` is native-only, recorded in the desktop app catalog
   and package manifest, and fails closed for WSL and for unsigned execution.
4. The Plasma pilot must verify package installation, SDDM/KWin startup, a real
   graphical framebuffer, and logind lock/log out/restart/shutdown actions
   before the package is marked signed or release-ready.
5. The validated Qt/KF6 shell is not removed by this decision. Plasma is an
   additional target until the pilot passes.

## Consequences

### Positive

- Preserves the WSL-first app contract that users and CI already depend on.
- Makes the native desktop roadmap explicit without overstating validation.
- Keeps two session choices isolated so the proven shell remains a fallback.

### Negative

- Native image validation grows by a compositor, display manager and graphics
  driver matrix.
- Session-selection UX and update/rollback behaviour must be designed before
  public release of the Plasma option.

### Neutral

- The existing `kaos desktop launch` dry-run path covers both sessions; actual
  execution still fails closed until the package manifest is release-ready.

## Validation criteria

- `kaos-plasma-session` is absent from WSL launch plans and present in native
  dry-run plans.
- A signed native image boots to SDDM, starts KWin and maps a nonblank Plasma
  window on a real or virtual display.
- Logind session actions are exercised in the Plasma session, not only in CI.
- The desktop package manifest marks the Plasma package signed only after the
  pilot evidence is recorded.

## PoC record (2026-11-30)

- Catalog, package manifest, shared baseline and CI gates were updated. The
  Plasma session remains `planned`; no graphical Plasma boot was performed in
  this ADR patch.
- A follow-up local pilot booted SDDM x11 autologin on Xvfb with KWin and
  plasmashell and captured a nonblank framebuffer. Logind lock/unlock commands
  were issued, but Xvfb has no console VT, so no hint transition or full
  log out/restart/shutdown matrix was exercised.
