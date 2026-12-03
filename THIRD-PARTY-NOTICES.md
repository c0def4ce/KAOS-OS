# KAOS-OS Third-Party Notices

Copyright notices, acknowledgements and third-party licence references for
all third-party dependencies included in KAOS-OS. Required by
`required_licenses.txt` (Priority 2, item 7).

This file aggregates notices; the authoritative per-component register is
`docs/licensing/components.json` and the package-level SBOM is
`docs/licensing/SBOM.spdx.json`.

## Third-party components

| Component | Licence | Copyright holder | Source |
|-----------|---------|------------------|--------|
| Qt Community Edition 6.x | LGPL-3.0-only | The Qt Company and contributors | https://www.qt.io/download-open-source |
| KDE Frameworks 6 (KConfig, KI18n, KWindowSystem) | LGPL-2.1-only OR LGPL-3.0-only OR LicenseRef-KDE-Accepted-LGPL | KDE contributors | https://develop.kde.org/products/frameworks/ |
| Breeze Icons 6.x | LGPL-3.0-only OR LicenseRef-KDE-Accepted-LGPL | KDE contributors | https://develop.kde.org/products/frameworks/ |
| KDE Plasma 6.x (native, upstream binary) | LGPL-2.1-or-later | KDE contributors | signed Ubuntu archive |
| KWin 6.x (native, upstream binary) | GPL-2.0-or-later | KDE contributors | signed Ubuntu archive |
| SDDM 6.x (native, upstream binary) | GPL-2.0-or-later | SDDM contributors | signed Ubuntu archive |
| Ubuntu base system 26.04.1 | Per-package | Canonical Ltd. and upstream authors | signed Ubuntu archive |
| Qwen2.5 models | Per-model (Apache-2.0 or custom) | Alibaba Cloud Qwen team | docs/ai/ |

## KAOS wallpapers (Toshiba HDD image)

Licence and source **unverified**. See `docs/licensing/ASSET-LICENCES.md`.
Do not treat as cleared until reviewed.

## Redistribution obligations

- LGPL-3.0-only Qt: provide source or an offer of source; allow relinking.
- LGPL-2.1-or-later Plasma / GPL-2.0-or-later KWin/SDDM: unmodified upstream
  binaries only; no KAOS source modifications to these components.
- Apache-2.0 model assets: retain licence and attribution notices (see
  `NOTICE`).
- All third-party licences must be preserved; do not relicense third-party
  code as KAOS code.

## Legal notice

Engineering policy, **not legal advice**. A lawyer must review the final
dependency set before public distribution.
