# Shared package baseline

`common-baseline.json` is the versioned inventory of common packages used by
both KAOS delivery targets (ADR-0003). It records:

- the pinned Ubuntu 26.04.1 `resolute`/`amd64` base;
- the signed upstream and KAOS apt sources;
- the shared open-source package set;
- the KAOS packages permitted for each adapter;
- an SPDX identifier and declared status for every entry.

The baseline is intentionally `release_ready: false` while the KAOS packages
are still declared as `planned`. That does not reopen the v1.0.0 gate:
`docs/desktop/packages.json` still owns the native shell release decision.

`plasma-desktop`, `plasma-workspace-wayland`, `kwin-x11` and `sddm` are declared
as native-only upstream binary packages under ADR-0009. The stable plane's
`breeze-gtk-theme`, `kde-config-gtk-style` and Falkon browser are also declared
native-only. None is installed by WSL first boot. CI checks exact stable-plan
coverage and adapter scope, but the validated pilot is x11; no Wayland session
was booted.

All 18 inputs of the planned `developer-toolchains` plane are declared as
signed Ubuntu upstream packages for both adapters. That is inventory only: the
earlier ten-tool Developer profile and rootless Podman are validated, but a
CMake/Ninja build on both adapters, distrobox and KDE `/etc/xdg` defaults remain
unvalidated.

The seven upstream inputs of the planned `installer-calamares` plane are
declared as native-only. No Calamares settings, branding modules or BIOS/UEFI
install have been built or booted, and live autologin is still part of the
current test image.

All 16 inputs of the planned `media-codecs` plane are declared as native-only
signed Ubuntu upstream packages. CI rejects both missing inputs and adapter
drift against the stable plan. No VA-API/VDPAU, PipeWire/Bluetooth or Dolphin
thumbnail pipeline has been built or booted.

## Adapters

| Adapter | Upstream packages | KAOS packages |
|---|---|---|
| `wsl` | Installed by `kaos-oobe.sh` on first boot from the signed Ubuntu repositories. | Staged as a plan for `kaos update`; WSL uses app-level integration per ADR-0001. |
| `native` | Installed by `prepare-live-root.sh` in the staged root. | Installed with the pinned version from the signed KAOS repository. |

`kaos-session` is native-only because it is a full session, not an individual
WSLg application. ADR-0010 also catalogues a planned native-only
`kaos-plasma-session`; it uses the ADR-0009 upstream binary channel and is not
part of the WSL plan.

## Rendering a plan

```bash
py tools/packaging/common_baseline.py --adapter native --json
py tools/packaging/common_baseline.py --adapter wsl \
  --upstream-list /tmp/kaos-upstream.txt \
  --kaos-list /tmp/kaos-kaos.txt
```

Both image-build scripts call the same renderer, so a manifest change affects
WSL and native inventory together. CI runs the `common-baseline` check in
`tools/ci/validate.py`; it rejects unknown sources, duplicate packages,
missing SPDX identifiers, adapter drift against `docs/desktop/packages.json`,
ADR-0009 SPDX or component drift against `docs/desktop/licenses.json`,
`installer-calamares`, `plasma-desktop`, `developer-toolchains` and
`media-codecs` input coverage and adapter drift against
`docs/release/stable-v1-plan.json`, a premature `release_ready` flag, and any
v1.0.0 plane that lacks a backing inventory. The `plane-coverage` check requires
`first-boot-services` to keep its dedicated marker/secret-checked inventory and
leaves post-1.0 directions intentionally unbacked.

## Licensing boundary

Upstream binaries come from the signed Ubuntu archive with their own SPDX
metadata; they are not first-party KAOS source. KAOS-built packages still
follow the ADR-0007 SPDX gate in `docs/desktop/licenses.json`. Native Plasma,
KWin and SDDM binaries use the separate ADR-0009 channel; no Plasma source is
vendored and WSL does not receive a compositor or display manager.
