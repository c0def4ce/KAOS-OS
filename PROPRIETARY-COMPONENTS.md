# KAOS-OS Proprietary Components

Identifies which components are proprietary and who owns the relevant rights.
Required for a defensible proprietary boundary.
Required by `required_licenses.txt` (Priority 1, item 5).

## Current designation

As of this writing, **no component is designated as proprietary**.

The KAOS desktop shell is first-party source published under
LGPL-3.0-or-later (`COPYING.LESSER`), not proprietary.

## How to designate a component as proprietary

1. Establish ownership in `COPYRIGHT-OWNERSHIP.md`.
2. Add an entry to the register below with the component name, owner,
   version and effective date.
3. Apply `LICENSE-PROPRIETARY.md` terms to that component only.
4. Record any contributor CLAs or IP assignments.

## Proprietary component register

| Component | Version | Owner | Effective date | Licence |
|-----------|---------|-------|----------------|---------|
| — | — | — | — | — |

(None designated.)

## What is NOT proprietary

The following are explicitly **not** covered by the proprietary licence,
even when included in KAOS-OS:

- KAOS desktop shell — LGPL-3.0-or-later
- Qt Community Edition — LGPL-3.0-only
- KDE Frameworks 6 — per-component upstream SPDX
- Plasma, KWin, SDDM — unmodified upstream Ubuntu binaries (their own GPL/LGPL terms)
- Ubuntu base packages — per-package upstream licences
- Qwen2.5 / AI model weights — per-model licences (`docs/licensing/AI-MODEL-LICENCES.md`)
- Fonts, icons, artwork, images and branding assets — per-asset licences
  (`docs/licensing/ASSET-LICENCES.md`)

## Legal notice

Engineering policy, **not legal advice**. Designating a component as
proprietary has real distribution consequences; have it reviewed by counsel
first.
