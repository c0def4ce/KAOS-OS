# KAOS-OS Licence Compliance Procedure

Procedures for checking licence compatibility and distribution obligations.
Required by `required_licenses.txt` (Priority 2, item 12).

## Scope

Applies to every component, package, model and asset included in a KAOS-OS
release image (WSL or native).

## Compliance checks (release gate)

1. **SPDX audit** — every dependency must have a valid SPDX expression in
   `docs/licensing/components.json` (and `docs/desktop/licenses.json` for the
   shell). Missing SPDX identifiers fail the build.
2. **GPL/AGPL gate** — GPL/AGPL-only first-party entries are rejected.
   Upstream GPL binaries (Plasma, KWin, SDDM) are native-only and marked
   `distribution: upstream-binary`, `policy: ADR-0009`.
3. **Proprietary boundary** — the proprietary licence
   (`LICENSE-PROPRIETARY.md`) applies only to components designated in
   `PROPRIETARY-COMPONENTS.md`. It must not be applied to the desktop shell,
   Qt, KDE, Ubuntu, Plasma, KWin, SDDM or third-party model assets.
4. **Asset review** — fonts, icons, artwork, images and branding assets must
   have a verified licence recorded in `docs/licensing/ASSET-LICENCES.md`.
   Unverified assets (e.g. the KAOS wallpapers installed on the Toshiba HDD
   image, `spdx: To-be-verified`) must not be bundled in a release.
5. **AI model review** — no model weights are bundled by default
   (ADR-0002). A bundle requires a recorded licence review.
6. **NOTICE retention** — Apache-2.0 and other attribution-requiring
   dependencies retain their upstream NOTICE files; see `NOTICE`.
7. **SBOM generation** — generate `docs/licensing/SBOM.spdx.json` at build
   time with package versions, suppliers and licences.

## Failure handling

- A failed licence check blocks the release gate (`release_ready` stays
  `false`).
- Unverified assets are excluded from release images unless a documented
  review clears them.
- Tampered or unsigned packages are rejected by apt hash-sum/signature
  verification.

## Review cadence

Re-run this procedure whenever a dependency is added, upgraded or replaced,
and before every public distribution.

## Legal notice

Engineering policy, **not legal advice**. A lawyer must review the final
dependency set before public distribution.
