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

The three wallpaper PNGs were **created/edited in Krita by you** (the
KAOS-OS maintainer) and exported to `C:\Users\321\Desktop\test\`. You are
the author and copyright holder.

Method: layer gradient over the base image, mascot icon added as a new
layer, exported as PNG.

PNG structural metadata (tEXt, zTXt, iTXt chunks) was checked: **none
found**. No embedded licence, author, source or copyright notice is
present in the files themselves.

## Derivative-work consideration

If the **base image** you gradiented over is the upstream Plasma Next
(Sub-Arctic) wallpaper, the result may be a derivative work of KDE
artwork licensed under LGPL-3.0-only or LicenseRef-KDE-Accepted-LGPL.
If the base image is your own, you own full copyright. Confirm which
before release.

## Licence status — yours to choose, not yet recorded

No licence has been assigned to these files. The `metadata.json` in the
KAOS wallpaper package on the Toshiba image does **not** assert a licence.
Before bundling these wallpapers in any release image:

1. Choose and record your licence (e.g. CC-BY-SA-4.0, CC-BY-4.0,
   All Rights Reserved, or another).
2. Confirm the source relationship (own base image, or derivative of
   Plasma Next wallpaper).
3. Update `docs/licensing/components.json` ("KAOS wallpapers" entry)
   with the confirmed SPDX identifier, and update `metadata.json` on the
   installed image to match.

## Asset register

| Asset | Licence | Copyright holder | Source | Modified | Status |
|-------|---------|------------------|--------|----------|--------|
| kaos-default-wallpaper-Next-light-5120x2880.png | To be chosen by author | KAOS-OS maintainer (you, Krita) | C:\Users\321\Desktop\test | 2026-12-02 | Licence TBD; derivative status TBD |
| kaos-default-wallpaper-Next-dark-5120x2880.png | To be chosen by author | KAOS-OS maintainer (you, Krita) | C:\Users\321\Desktop\test | 2026-12-02 | Licence TBD; derivative status TBD |
| kaos-default-wallpaper-Next-dark-7680x2160.png | To be chosen by author | KAOS-OS maintainer (you, Krita) | C:\Users\321\Desktop\test | 2026-12-02 | Licence TBD; derivative status TBD |
| Breeze icons (KDE Frameworks 6) | LGPL-3.0-only OR LicenseRef-KDE-Accepted-LGPL | KDE e.V. | upstream | — | Recorded |
| KAOS main icon / mascot images | Unverified | Unverified | repo root (KAOS_main_icon.png, KAOS_Mascot.jpg, KAOS-OS.png, KAOS-OS_512.png, Concept01.jpg) | — | Pending review |

## Branding assets

KAOS name, logo and identity are addressed in `TRADEMARKS.md` and
`TRADEMARK-LICENCE.md`. Artwork assets are not licensed under the KAOS
proprietary licence merely by being included in KAOS-OS.

## Legal notice

Engineering policy, **not legal advice**. A lawyer must review asset
licences before any public distribution.
