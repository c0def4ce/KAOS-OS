# KAOS validation matrix (Phase 4 PoC)

`matrix.json` is the machine-checkable form of `KAOS.txt` section 12. Each case
has an id, dimension, description, status and evidence.

- `validated`: observed on the recorded host with reproducible evidence.
- `partial`: some evidence exists, but the full case remains open.
- `planned`: defined in the spec and not yet exercised.

Run `py tools/ci/validation_matrix.py` for a summary or
`py tools/ci/validation_matrix.py --json` for the full report. The harness
checks that every required dimension is represented, ids are unique and
non-validated statuses are not silently marked as complete.

The shipped PoC records 48 cases: 33 validated, 5 partial and 10 planned. The
validated cases cover the recorded Windows/WSL host, clean install/OOBE, WSLg
display access and the app-level WSL Desktop contract, the real CPU and HIP
inference runs, the signed model manifest gate, the installed Tier A and
downloadable Tier B and Tier C licensed models, the signed desktop package
build/install and in-place update paths, desktop accessibility and German
localisation, signed package rollback/uninstall with data retention, signed WSL
image rollback/uninstall, Windows Terminal profile cleanup, the filesystem/network
stress run, mirrored networking with an explicit elevated firewall rule, the WSL
Server service lifecycle, and the WSL Developer profile with a real rootless
Podman container. The stress
run covered ext4 and `/mnt/c` case behaviour, one-owner managed locks across
PowerShell and WSL, mixed cross-OS writes, and host-to-WSL NAT loopback after
the capabilities call. The earlier HIP run used ROCm 7.2.4 with ROCDXG 1.2.0;
the pinned ROCm 10.2.0 stack was then installed from AMD's signed `ubuntu2604`
apt repository and served a real `GPU OK` completion on `gfx1200` with the
pinned llama.cpp commit. The full pinned contract is still partial because the
host is Windows 26H2 rather than 25H2; native images, native ext4 and VPN/proxy
networking also remain open. The native Plasma pilot is validated locally:
`dist/vm-test/verify/plasma-pilot/` records SDDM x11 autologin on Xvfb, KWin and
`plasmashell` from unmodified upstream packages, a `Type=x11`/`State=online`
logind session, and a nonblank 800x600 XWD capture. `Active=no` and unchanged
lock hints are kept verbatim because Xvfb has no console VT. The ISO and images
are local-only and `kaos-plasma-session` remains planned. The stable
`plasma-desktop` plane's inputs are declared native-only in the common baseline
with CI coverage, but the validated pilot is x11 and no Wayland session was
booted.
The stable v1.0.0 plan adds four planned cases for Calamares, expanded developer
toolchains, system-level first-boot services and media codecs; they are encoded
in `docs/release/stable-v1-plan.json` and are not yet built or booted. The
developer toolchain inventory is declared in `common-baseline.json` for both
adapters, but only the earlier ten-tool Developer profile and rootless Podman
are validated; CMake/Ninja on both adapters, distrobox and KDE `/etc/xdg`
defaults remain open. The Calamares inputs are declared native-only in the
shared baseline, but no installer configuration, branding package or BIOS/UEFI
install has been built or booted. The first-boot inputs are declared in
`docs/native/first-boot-services.json` with marker and secret invariants checked
by CI, but no unit is implemented and the live root still has autologin and test
credentials. The media codec inputs are declared native-only in the shared
baseline with adapter drift rejected, but no VA-API/VDPAU, PipeWire/Bluetooth or
thumbnail pipeline has been built or booted. CI now requires every v1.0.0 plane
to have a backing inventory, but that gate checks declaration only and does not
mark any plane validated. Security reporting now uses GitHub private
vulnerability reporting.

The cross-OS and profile checks are reproducible with
[`tools/connect/validate-filesystem.sh`](../../tools/connect/validate-filesystem.sh)
and
[`tools/connect/validate-server-profile.sh`](../../tools/connect/validate-server-profile.sh).
The Developer profile is prepared and checked by
[`tools/connect/setup-developer-tools.sh`](../../tools/connect/setup-developer-tools.sh)
and
[`tools/connect/validate-developer-tools.sh`](../../tools/connect/validate-developer-tools.sh).
The WSL Desktop contract is checked by
[`tools/desktop/validate-wsl-profile.sh`](../../tools/desktop/validate-wsl-profile.sh).
The temporary mirrored-mode run is reproducible with
[`tools/connect/windows/validate-mirrored.ps1`](../../tools/connect/windows/validate-mirrored.ps1);
see [`docs/connect/README.md`](../connect/README.md) for the recorded evidence.
