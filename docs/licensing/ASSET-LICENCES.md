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

## Verification performed (2026-12-02)

PNG structural metadata (tEXt, zTXt, iTXt chunks) was checked for all three
files: **none found**. No embedded licence, author, source or copyright
notice is present in the files themselves.

## Licence status — TO BE VERIFIED

The licence and source of the modified wallpaper PNGs have **not** been
verified. The light variant is described as the KAOS Devourer composite over
the Plasma Next background, i.e. a derivative work of an upstream KDE wallpaper.
Before bundling these wallpapers in any release image or advertising them as
KAOS defaults:

1. Obtain the actual licence and source of each modified wallpaper file.
2. Record the licence, copyright holder, source URL/path and modification
   date in the register below.
3. Confirm you have the right to license/distribute under the claimed terms
   (the `metadata.json` in the KAOS wallpaper package provisionally claims
   `CC-BY-SA-4.0`, but that is **not** verified).
4. Update `docs/licensing/components.json` ("KAOS wallpapers" entry,
   `spdx: To-be-verified`) with the confirmed SPDX identifier.

## Asset register

| Asset | Licence | Copyright holder | Source | Modified | Status |
|-------|---------|------------------|--------|----------|--------|
| kaos-default-wallpaper-Next-light-5120x2880.png | Unverified | Unverified | C:\Users\321\Desktop\test | 2026-12-02 | Pending review — PNG metadata checked, none found |
| kaos-default-wallpaper-Next-dark-5120x2880.png | Unverified | Unverified | C:\Users\321\Desktop\test | 2026-12-02 | Pending review — PNG metadata checked, none found |
| kaos-default-wallpaper-Next-dark-7680x2160.png | Unverified | Unverified | C:\Users\321\Desktop\test | 2026-12-02 | Pending review — PNG metadata checked, none found |
| Breeze icons (KDE Frameworks 6) | LGPL-3.0-only OR LicenseRef-KDE-Accepted-LGPL | KDE e.V. | upstream | — | Recorded |
| KAOS main icon / mascot images | Unverified | Unverified | repo root (KAOS_main_icon.png, KAOS_Mascot.jpg, KAOS-OS.png, KAOS-OS_512.png, Concept01.jpg) | — | Pending review |

## Branding assets

KAOS name, logo and identity are addressed in `TRADEMARKS.md` and
`TRADEMARK-LICENCE.md`. Artwork assets are not licensed under the KAOS
proprietary licence merely by being included in KAOS-OS.

## Legal notice

Engineering policy, **not legal advice**. A lawyer must review asset
licences before any public distribution.
