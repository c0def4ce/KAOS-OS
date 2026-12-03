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

The three wallpaper PNGs were **created/edited in Krita by the KAOS-OS
maintainer** and exported to `C:\Users\321\Desktop\test\`. You are the
author and copyright holder unless the files incorporate third-party
artwork.

PNG structural metadata (tEXt, zTXt, iTXt chunks) was checked: **none found**.
No embedded licence, author, source or copyright notice is present in the
files themselves.

## Derivative-work consideration

The light variant is described as the KAOS Devourer composite over the
Plasma Next (Sub-Arctic) background. If you started from the upstream Plasma
Next wallpaper and composited over it, the result may be a derivative work
of KDE artwork licensed under LGPL-3.0-only or LicenseRef-KDE-Accepted-LGPL.
Confirm the source relationship before release. If created entirely from
scratch in Krita, you own full copyright.

## Licence status — confirm before bundling

The `metadata.json` in the KAOS wallpaper package provisionally claims
`CC-BY-SA-4.0`. As the author, you can confirm this or choose a different
licence. Before bundling these wallpapers in any release image:

1. Confirm the licence (CC-BY-SA-4.0 or another) and record it below.
2. Confirm the source relationship (original Krita work, or derivative of
   Plasma Next wallpaper).
3. Update `docs/licensing/components.json` ("KAOS wallpapers" entry) with
   the confirmed SPDX identifier.

## Asset register

| Asset | Licence | Copyright holder | Source | Modified | Status |
|-------|---------|------------------|--------|----------|--------|
| kaos-default-wallpaper-Next-light-5120x2880.png | CC-BY-SA-4.0 (provisional) | KAOS-OS maintainer (Krita) | C:\Users\321\Desktop\test | 2026-12-02 | Confirm licence + derivative-work status |
| kaos-default-wallpaper-Next-dark-5120x2880.png | CC-BY-SA-4.0 (provisional) | KAOS-OS maintainer (Krita) | C:\Users\321\Desktop\test | 2026-12-02 | Confirm licence + derivative-work status |
| kaos-default-wallpaper-Next-dark-7680x2160.png | CC-BY-SA-4.0 (provisional) | KAOS-OS maintainer (Krita) | C:\Users\321\Desktop\test | 2026-12-02 | Confirm licence + derivative-work status |
| Breeze icons (KDE Frameworks 6) | LGPL-3.0-only OR LicenseRef-KDE-Accepted-LGPL | KDE e.V. | upstream | — | Recorded |
| KAOS main icon / mascot images | Unverified | Unverified | repo root (KAOS_main_icon.png, KAOS_Mascot.jpg, KAOS-OS.png, KAOS-OS_512.png, Concept01.jpg) | — | Pending review |

## Branding assets

KAOS name, logo and identity are addressed in `TRADEMARKS.md` and
`TRADEMARK-LICENCE.md`. Artwork assets are not licensed under the KAOS
proprietary licence merely by being included in KAOS-OS.

## Legal notice

Engineering policy, **not legal advice**. A lawyer must review asset
licences before any public distribution.
