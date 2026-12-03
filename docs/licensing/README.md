# KAOS-OS Licensing — component register and compliance

This directory holds the machine-readable component-by-component licence
register, the Software Bill of Materials (SBOM), and the asset/model
licence records required by `required_licenses.txt`.

## Files

- `components.json` — component-by-component licence register (machine-readable)
- `SBOM.spdx.json` — Software Bill of Materials (packages, versions, suppliers, licences)
- `LICENCE-COMPLIANCE.md` — procedure for checking licence compatibility and distribution obligations
- `AI-MODEL-LICENCES.md` — model-specific licensing, attribution and redistribution conditions
- `ASSET-LICENCES.md` — attribution and permissions for icons, fonts, artwork and images

## Source of truth

The component register `components.json` is authoritative for the release
gate in `kaos/desktop/licensing.py`. `docs/desktop/licenses.json` remains
the shell/desktop package manifest; these two registers are reconciled per
`required_licenses.txt` row 104 and must not drift.

## Legal notice

Engineering policy, **not legal advice**. A lawyer must review the final
dependency set before public distribution.
