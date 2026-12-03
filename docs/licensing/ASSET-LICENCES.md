# KAOS-OS Asset Licences

Attribution and permissions for icons, fonts, artwork, images and other
non-code assets. Required by `required_licenses.txt` (Priority 2, item 11)
and reconciled with `docs/desktop/licenses.json`.

## Default wallpapers (Toshiba HDD image, installed 2026-12-02)

The KAOS wallpaper package installs into the installed root at:

- `/usr/share/wallpapers/KAOS/` — named "KAOS" wallpaper entry with `metadata.json`
  (light 5120×2880, dark 5120×2880, dark ultrawide 7680×2160)
- `/usr/share/wallpapers/Next/` — replaces the stock Plasma "Next" (Sub-Arctic)
  default images (light + dark 5120×2880, dark 7680×2160); the Breeze SDDM
  greeter reads `Next/contents/images/5120x2880.png`, so this artwork appears on
  the login screen and as the default desktop wallpaper.

Source files: `C:\Users\321\Desktop\test\kaos-default-wallpaper-Next-*.png`

## Authorship (2026-12-02)

The three wallpaper PNGs are **derivative works of the KDE Plasma Next
(Sub-Arctic) wallpapers**, edited by you in Krita (layer gradient over the
base image, mascot icon added as a new layer) and exported to
`C:\Users\321\Desktop\test\`.

Copyright:
- **Original artwork**: KDE e.V. and contributors (Plasma Next wallpapers)
- **Your modifications** (gradient, mascot layer): you, the KAOS-OS maintainer

Method: layer gradient over the base image, mascot icon added as a new
layer, exported as PNG.

PNG structural metadata (tEXt, zTXt, iTXt chunks) was checked: **none
found**. No embedded licence, author, source or copyright notice is
present in the files themselves.

## Licence

**SPDX: `LGPL-3.0-only OR LicenseRef-KDE-Accepted-LGPL`** — matching the
KDE artwork terms used elsewhere in this repository (Breeze Icons, KDE
Frameworks). As derivative works of KDE artwork, these wallpapers must
retain KDE's licence and attribution.

Attribution required:
- Original artwork: © KDE e.V. and contributors — Plasma Next (Sub-Arctic) wallpapers
- Modifications: © [your name], KAOS-OS maintainer

Before bundling these wallpapers in any release image:

1. Update `metadata.json` on the installed image to carry this SPDX
   expression and the KDE attribution above.
2. Confirm `docs/licensing/components.json` ("KAOS wallpapers" entry)
   reflects the same SPDX identifier.

## Asset register

| Asset | Licence | Copyright holder | Source | Modified | Status |
|-------|---------|------------------|--------|----------|--------|
| kaos-default-wallpaper-Next-light-5120x2880.png | LGPL-3.0-only OR LicenseRef-KDE-Accepted-LGPL | KDE e.V. and contributors (original); KAOS-OS maintainer (modifications) | C:\Users\321\Desktop\test | 2026-12-02 | Recorded |
| kaos-default-wallpaper-Next-dark-5120x2880.png | LGPL-3.0-only OR LicenseRef-KDE-Accepted-LGPL | KDE e.V. and contributors (original); KAOS-OS maintainer (modifications) | C:\Users\321\Desktop\test | 2026-12-02 | Recorded |
| kaos-default-wallpaper-Next-dark-7680x2160.png | LGPL-3.0-only OR LicenseRef-KDE-Accepted-LGPL | KDE e.V. and contributors (original); KAOS-OS maintainer (modifications) | C:\Users\321\Desktop\test | 2026-12-02 | Recorded |
| Breeze icons (KDE Frameworks 6) | LGPL-3.0-only OR LicenseRef-KDE-Accepted-LGPL | KDE e.V. | upstream | — | Recorded |
| KAOS main icon / mascot images | Unverified | Unverified | repo root (KAOS_main_icon.png, KAOS_Mascot.jpg, KAOS-OS.png, KAOS-OS_512.png, Concept01.jpg) | — | Pending review |

## Branding assets

KAOS name, logo and identity are addressed in `TRADEMARKS.md` and
`TRADEMARK-LICENCE.md`. Artwork assets are not licensed under the KAOS
proprietary licence merely by being included in KAOS-OS.

## Legal notice

Engineering policy, **not legal advice**. A lawyer must review asset
licences before any public distribution.
