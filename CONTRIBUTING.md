# KAOS-OS Contributing

Contribution rules for KAOS-OS, linking to the Contributor Licence
Agreement (`CLA.md`). Required by `required_licenses.txt` (Priority 3,
item 14).

## How to contribute

1. Read `CLA.md` and sign a Contributor Licence Agreement before submitting
   external contributions.
2. Fork the repository, create a feature branch and submit a pull request.
3. Ensure your change passes `py tools/ci/validate.py` and the relevant
   licensing gate (`kaos desktop licenses` for desktop changes).
4. Do not add third-party code, models or assets without recording their
   licence in `docs/licensing/components.json` and
   `docs/licensing/ASSET-LICENCES.md` as appropriate.
5. Do not apply the KAOS proprietary licence to third-party components.

## Licensing expectations

- First-party KAOS shell contributions: LGPL-3.0-or-later (`COPYING.LESSER`).
- First-party proprietary core contributions: only if designated in
  `PROPRIETARY-COMPONENTS.md` and covered by `LICENSE-PROPRIETARY.md`.
- Third-party contributions: retain the upstream licence; record SPDX and
  copyright in the component register.

## Code of conduct

Be respectful and constructive. Harassment and abusive behavior are not
tolerated.

## Legal notice

Engineering policy, **not legal advice**. Have the CLA and contribution
process reviewed by counsel before accepting external contributions.
