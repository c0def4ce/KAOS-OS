# KAOS-OS

Kinetic AI Orchestration System — a WSL-first Ubuntu 26.04.1 platform with a
native Qt/KDE desktop, Windows interop via KAOS Connect, and modular local AI.

The tracked documents in `docs/`, `kaos/` and `web/` are the authoritative
source of truth for this repository. The untracked notes under
`.future_features/` are planning provenance only; they are not bundled with the
source release and are not release evidence.

## Layout

| Path | Purpose |
|---|---|
| `.future_features/` | Untracked planning notes (provenance only; not release evidence). |
| `docs/adr/` | Architecture decisions 0001–0010. |
| `docs/api/` | Frozen Platform API v0 contract. |
| `docs/desktop/` | Qt/KDE licence manifest, package manifest and session contract. |
| `docs/packaging/` | Versioned common package baseline for WSL and native images. |
| `docs/ai/` | Signed PoC model manifest, public keyring and licence review. |
| `docs/validation/` | Machine-checkable validation matrix and evidence notes. |
| `docs/connect/` | Windows/WSL filesystem and NAT validation evidence. |
| `docs/support/` | Draft support and rollout policy. |
| `docs/release/` | Release-gate checklist, stability audit, stable v1.0.0 capability plan and v1.0.0 progress report. |
| `docs/licensing/` | Component licence register, SBOM, asset/model licence records and compliance procedure. |
| `docs/testing/` | Test-stage labels (T0 to T6), boot instructions and how to run the tests. |
| `tools/test/` | Test-stage runner: runs the stages, saves redacted results and uploads them. |
| `web/` | Static public site with GitHub Pages deployment workflow. |
| `docs/update/` | Signed lifecycle manifest schema and CLI commands. |
| `tools/build/` | `.wsl` and native ISO PoC scripts plus WSL config. |
| `tools/packaging/` | GPG-signed apt repository builder. |
| `tools/ai/` | Pinned llama.cpp CPU/HIP build and ROCm validation scripts. |
| `tools/desktop/` | Minimal Qt/KF6 KAOS desktop package build. |
| `tools/doctor/` | Platform/driver preflight (`kaos doctor`). |
| `docs/log/` | Redacted diagnostic reports and GitHub issues upload. |
| `tools/connect/` | Cross-OS filesystem lock, mixed-write and NAT validation. |
| `tools/ci/` | Offline checks for specs, manifests, matrix and sources. |
| `kaos/` | Platform API, CLI, Connect, AI runtime, agent and desktop modules. |
| `tests/` | Stdlib unit tests. |
| `externals/` | Cached, checksum-verified Ubuntu WSL image. |

## Quick start (Windows / WSL)

```powershell
wsl --install --from-file .\kaos.wsl
wsl -d kaos --exec kaos doctor
```

Inside a WSL distro with this repository mounted:

```bash
export PYTHONPATH="$PWD"
python3 -m kaos status
python3 -m kaos doctor
python3 -m kaos desktop validate
python3 -m kaos desktop probe
python3 -m kaos profile list
python3 -m kaos log report
python3 -m kaos log -report --upload
```

`kaos log report` writes a redacted JSON diagnostic report locally. Add
`--upload` to create it in the repository's `issues/YYYY-MM-DD/` directory via
the GitHub Contents API. Uploads require `KAOS_GITHUB_TOKEN` in the environment;
the token is never written to the report. See [`docs/log/README.md`](docs/log/README.md).

## AI PoC

```bash
python3 -m kaos ai catalog
python3 -m kaos ai manifest-verify \
  --manifest docs/ai/qwen2.5-0.5b-instruct-q4-k-m.json \
  --signature docs/ai/qwen2.5-0.5b-instruct-q4-k-m.sig \
  --keyring docs/ai/kaos-model-keyring.gpg
python3 -m kaos ai install \
  --catalog-id qwen2.5-0.5b-instruct-q4-k-m \
  --catalog docs/ai/qwen2.5-0.5b-instruct-q4-k-m.json \
  --signature docs/ai/qwen2.5-0.5b-instruct-q4-k-m.sig \
  --keyring docs/ai/kaos-model-keyring.gpg
python3 -m kaos ai serve --id qwen2.5-0.5b-instruct-q4-k-m --device cpu
```

Signed Tier B Qwen2.5-14B and Tier C Qwen2.5-32B manifests are also in
`docs/ai/`. Substitute their ids in the install and serve commands; their
declared 8192 and 4096 contexts were validated on a 16 GB GPU.

For GPU inference on the pinned AMD-signed ROCm 10.2.0 stack, build the pinned
HIP runtime and start the Platform API so VRAM preflight can read `/v0/gpu`:

```bash
GPU_TARGETS=gfx1200 ./tools/ai/build-llama.sh /opt/kaos/llama-hip-10.2 hip
export KAOS_LLAMA_SERVER=/opt/kaos/llama-hip-10.2/bin/llama-server
export HSA_ENABLE_DXG_DETECTION=1
python3 -m kaos.platform_api.server
python3 -m kaos ai serve --id qwen2.5-0.5b-instruct-q4-k-m --device auto
```

See [`tools/ai/README.md`](tools/ai/README.md) for the signed apt repository
setup and the recorded `gfx1200` completion.

## Desktop packages

```bash
./tools/desktop/build-desktop.sh /tmp/kaos-desktop-artifacts \
  'KAOS Desktop <desktop@kaos.invalid>'
```

This produces five `.deb` files and a GPG-signed apt repository. The shipped
`docs/desktop/packages.json` keeps `release_ready: false` until a native desktop
session and ISO image are validated.

## Signed lifecycle

```bash
kaos update check
kaos update rollback --to 0.1.0 --apply
kaos update rollback --to 0.1.0 --image --apply
kaos update uninstall --apply
```

Every plan is derived from a local manifest of signed artifacts and verified
before execution; without `--apply` the commands are read-only dry runs. See
[`docs/update/README.md`](docs/update/README.md) for the manifest schema.

## Validation

```bash
py tools/test/run.py --local-only
py -m unittest discover -s tests -q
py tools/ci/validate.py
py tools/ci/validation_matrix.py
py tools/ci/support_policy.py
py tools/ci/release_gate.py
py tools/ci/pages_workflow.py
py tools/ci/verify_externals.py --require-wsl
py tools/packaging/common_baseline.py --adapter native --json
```

`py tools/test/run.py` runs the labelled test stages T0 to T6 (static checks,
unit tests, clean export, local artifacts, and the live, desktop and Plasma
boots), saves a redacted result, and uploads it to `test-results/` when
`KAOS_GITHUB_TOKEN` is set. Boot stages need a WSL distribution with QEMU named
in `KAOS_TEST_WSL_DISTRO`. Step-by-step instructions for booting KAOS and running
the tests are in [`docs/testing/README.md`](docs/testing/README.md).

Inside `kaos-build`, the cross-OS stress case is reproducible with:

```bash
bash /mnt/c/Users/321/Desktop/KAOS-OS/tools/connect/validate-filesystem.sh
```

## Current status

**v1.0.0 at a glance (1 Dec 2026):** the minimal-stability release gate is
reached (`release_ready: true`, no open blockers). The stable v1.0.0 release
stage is not reached yet: all five v1.0.0 capability planes are still planned,
and the stable plan remains `release_ready: false`. Three blockers are closed,
four are mitigated and none are open. The first-boot services plane now has a
marker-gated unit and a verified installed-boot cycle; the other four planes
remain unbuilt. The full breakdown, with what remains, is in
[`docs/release/v1-progress.md`](docs/release/v1-progress.md).

- **Phase 0**: real WSL image build, install, OOBE and doctor validation passed.
- **Phase 1**: WSLg, signed apt repository, signed `.deb` install and tamper
  rejection passed. Managed one-owner locks, mixed Windows/Linux writes and
  default NAT loopback also passed.
- **Phase 2**: signed Apache-2.0 Qwen2.5-0.5B GGUF served real completions via
  CPU and ROCm/HIP on `gfx1200`. The pinned AMD-signed ROCm 10.2.0 stack served
  `GPU OK` with the pinned llama.cpp commit. Signed Tier B Qwen2.5-14B and
  Tier C Qwen2.5-32B downloads served `TIER B OK` and `TIER C OK` at their
  declared 8192 and 4096 contexts on the 16 GB card. The exact Windows 25H2
  host pin remains unvalidated because this machine runs 26H2.
- **Phase 3**: Qt/KF6 `kaos-session` plus four helper packages were built,
  signed, installed and gate-checked in WSL. Accessibility markers, a German
  localisation catalogue and an expanded panel/launcher/notification/settings
  shell were validated. A non-bootable data ISO was staged, then a bootable
  live ISO and a persistent EFI install were exercised under QEMU. Version
  0.1.3 wires the shell's lock/log out/restart/shutdown menu entries to logind
  D-Bus; no privileged action was invoked in a real session. Four local virtual
  profiles booted to the KAOS login, and the highspec desktop ISO produced a
  nonblank 640x240 KAOS window capture. Those images and results are local-only.
- **Phase 4**: validation matrix and draft support policy are enforced by CI.
  Signed in-place updates plus package and WSL image rollback/uninstall,
  including Windows Terminal profile cleanup with data retention, passed and
  are exposed as dry-run-by-default `kaos update` commands. Connect ownership,
  mixed cross-OS writes, default NAT, the app-level WSL Desktop contract, the
  WSL Server and Developer profiles (including a real rootless Podman
  container), and mirrored-mode connectivity with an explicit elevated
  firewall rule in both directions are validated. The mirrored run was restored
  to default NAT and the temporary rule was removed. A machine-checked release
   gate audits blockers and artifact checksums; logind lock/unlock commands
   were issued in the local Plasma pilot, but no console VT transition occurred
   and the full action matrix remains unexercised. The public
   roadmap now discloses native-image and host/network limits against the
   validated minimum rig, so the gate is unblocked with `release_ready: true`
   and v1.0.0 is announced for public official release at minimal stability.
   `kaos log report` writes a redacted JSON diagnostic report with explicit
   GitHub issues upload. The shared signed package baseline is now defined in
   `docs/packaging/common-baseline.json` and consumed by both WSL and native
   image builds. The stable developer-toolchain inputs are declared in the same
   baseline for both adapters, but the expanded build/CI matrix remains unbuilt
   and unbooted. The Calamares installer inputs are declared native-only in the
   same baseline, with no installer built or booted. The media codec inputs are
   also declared native-only, with no audio, Bluetooth or hardware-decode
   pipeline built or booted. The first-boot inputs are now declared in a marker/secret-checked inventory and a
   marker-gated systemd unit was implemented: it creates the first user, enables
   ufw with deny-incoming/allow-outgoing and loopback only, and enables automatic
   security updates, writing `/var/lib/kaos/first-boot-complete` only after
   success. A persistent EFI install path was verified under QEMU with a full
   first-boot and reboot cycle. The same image preparation path produces a
   USB-installable disk image that fills the target drive and resets first-boot
   state, so a tester can boot from USB and run the setup interactively. ADR-0009
   and ADR-0010 add native-only Plasma groundwork: an
   upstream binary licence channel and a planned second native session. A local
   pilot installed and booted unmodified upstream Plasma/KWin/SDDM on Xvfb and
   captured a nonblank framebuffer; the shipped session remains Qt/KF6, the
   second session remains planned, and no KAOS Plasma package was built or
   signed. The stable Plasma plane's inputs are declared native-only with CI
   coverage, but the pilot is x11 and no Wayland session was booted. The local
   design notes for
   Calamares, developer toolchains, first-boot services and media codecs are now
   encoded in
   `docs/release/stable-v1-plan.json` as planned v1.0.0 planes; the server hub
   and direct cloud transfer are recorded as post-1.0 directions. CI now requires
   a backing inventory for every v1.0.0 plane; post-1.0 directions are
   intentionally unbacked. The untracked notes remain unbundled and are not
   release evidence.

   A test-stage runner (`py tools/test/run.py`) runs seven labelled stages T0 to
   T6, from static checks through live, desktop and Plasma boots, and uploads a
   redacted result to `test-results/` by default. A human-readable progress
   report is published at `docs/release/v1-progress.md`.

## Important limitations

- No model weights, llama.cpp binaries or Qt/KDE source packages are bundled in
  this repository.
- The Platform API binds only loopback adapters; adapter notes describe system
  changes but do not apply firewalls or systemd units.
- MCP tools are deny-by-default and require explicit approval; filesystem scope
  comes only from local configuration.
- The support policy is published: security reports use GitHub private
  vulnerability reporting and `release_ready` is true. Minimum system requirements
  are exactly: CPU: AMD Ryzen 5700X, GPU: AMD Raedon 9060 XT, RAAM: 32 GB,
  Storage: 50 GB.
- Deliveries are committed and pushed to `origin/main`; the release gate is open
  and KAOS-OS v1.0.0 will be released officially at minimal stability.
