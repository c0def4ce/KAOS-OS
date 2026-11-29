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

The shipped PoC records 39 cases: 27 validated, 5 partial and 7 planned. The
validated cases cover the recorded Windows/WSL host, clean install/OOBE, WSLg
display access and the app-level WSL Desktop contract, the real CPU and HIP
inference runs, the signed model manifest gate, the installed Tier A and
downloadable Tier B and Tier C licensed models, the signed desktop package
build/install and in-place update paths, desktop accessibility and German
localisation, signed package rollback/uninstall with data retention, signed WSL
image rollback/uninstall, Windows Terminal profile cleanup, the filesystem/network
stress run, the WSL Server service lifecycle, and the WSL Developer profile with
a real rootless Podman container. The stress
run covered ext4 and `/mnt/c` case behaviour, one-owner managed locks across
PowerShell and WSL, mixed cross-OS writes, and host-to-WSL NAT loopback after
the capabilities call. The earlier HIP run used ROCm 7.2.4 with ROCDXG 1.2.0;
the pinned ROCm 10.2.0 stack was then installed from AMD's signed `ubuntu2604`
apt repository and served a real `GPU OK` completion on `gfx1200` with the
pinned llama.cpp commit. The full pinned contract is still partial because the
host is Windows 26H2 rather than 25H2; native images, native ext4, the elevated
firewall-rule and VPN/proxy networking cases, and a real security contact also
remain open. Mirrored networking was exercised in both directions with
`firewall=true`, but the explicit per-port rule could not be added without
elevation.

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
