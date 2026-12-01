# KAOS-OS v1.0.0 progress

Status as of 2026-11-30, from commit `ea2835a` and the records in `docs/`.
This page is the human-readable summary of `docs/release/checklist.json`,
`docs/release/stable-v1-plan.json` and `docs/validation/matrix.json`. When they
disagree, the machine-checked records win.

## Two different milestones

| Milestone | State | Meaning |
|---|---|---|
| Minimal-stability gate (local PoC) | **Reached** (`status: ready`, `release_ready: true`, no open blockers) | The project's own declared gate for announcing v1.0.0 at minimal stability. |
| Stable v1.0.0 release stage | **Not reached** (`release_ready: false` in the stable plan) | Four of five v1.0.0 capability planes are still `planned`; Calamares is `partial`. |

The gate being open does not mean the stable release is finished. The
published support policy covers only the validated minimum rig.

## Stable v1.0.0 planes

| Plane | Horizon | Adapters | Status | Still needed |
|---|---|---|---|---|
| Calamares installer | v1.0.0 | native | partial | BIOS and UEFI installs boot in a VM with no live autologin left behind. Config exists; install not yet run. |
| Plasma desktop | v1.0.0 | native | planned | SDDM boots a Wayland Plasma session. The shipped session is still Qt/KF6. |
| Developer toolchains | v1.0.0 | WSL, native | planned | A C/C++ project builds with CMake and Ninja on both adapters. The WSL Developer profile with rootless Podman is validated; the expanded matrix is not built. |
| First-boot services | v1.0.0 | native | planned | Marker-gated one-shot units, and a fresh install that reaches first login with identity, firewall and update hygiene set. |
| Media codecs | v1.0.0 | native | planned | VAAPI on AMD hardware, PipeWire with Bluetooth pairing, and codec-clean thumbnails. |
| Server hub | post-1.0 | native | planned | Direction only. |
| Cloud direct transfer | post-1.0 | WSL, native | planned | Direction only. |
| Universal installer compatibility | post-1.0 | native | planned | Direction only. |
| Application installer framework | post-1.0 | native | planned | Direction only. |

One plane now has boot evidence: the Calamares installer plane has a verified BIOS and UEFI install/boot cycle. The other four planes remain unbuilt. The inputs for each plane
are declared and checked in CI, and the `plane-coverage` check requires a
backing inventory for every v1.0.0 plane.

## Blockers

| Blocker | Status |
|---|---|
| Security contact | closed |
| Developer toolchain | closed |
| Pages enablement | closed |
| Native image flows | mitigated |
| Windows 25H2 pin | mitigated |
| Network variants | mitigated |
| Older WSL builds | mitigated |

No blocker is open. A **mitigated** blocker is disclosed and bounded, but not
closed. The four mitigated blockers are:

- **Native image flows:** QEMU/OVMF boots and install/rollback/uninstall are
  validated. Physical Secure Boot, the full logind console matrix and a real
  session manager are not.
- **Windows 25H2 pin:** the exact pin needs a 25H2 host. This machine is 26H2.
- **Network variants:** mirrored mode with the explicit firewall rule passed in
  both directions. VPN and proxy setups are not tested.
- **Older WSL builds:** the Store minimum and Windows 22H2/24H2 cannot be
  reproduced on this host.

## Validation evidence

- **Matrix:** 48 cases, 33 validated, 6 partial, 9 planned.
- **Required checks:** 21. 16 validated and 5 partial: `common-package-baseline`,
  `native-first-boot-inventory`, `stable-v1-capability-plan`,
  `test-stage-runner` and `validation-matrix`.
- **Unit tests:** 324 pass, 2 skipped. The full suite runs in about 6 seconds.
- **Test stage `1.0.0-test.1`:** seven stages, T0 static through T6 boot plasma
  pilot. The last full run, on `ea2835a`, passed all seven in 708 seconds. Its
  redacted result is uploaded under `test-results/2026-11-30/`.

## What is left to reach stable v1.0.0

1. Run the Calamares wizard end-to-end and prove a real install from the wizard.
2. Ship Plasma as the native session on Wayland, not only as an X11 pilot.
3. Finish the expanded developer-toolchain build and CI matrix on both adapters.
4. Implement and boot the first-boot services, with no autologin or passwordless
   sudo left after install.
5. Build the media-codec pipeline and validate it on AMD hardware.
6. Close the mitigated blockers with evidence: physical Secure Boot, the full
   logind matrix, the 25H2 host pin, VPN/proxy networking and older WSL builds.
7. Update the matrix and checklist in the same change, and set
   `release_ready: true` in the stable plan only when every v1.0.0 plane is
   built, booted and validated.

## How to reproduce the checks

```powershell
py tools/ci/validate.py
py tools/ci/release_gate.py --json
py -m unittest discover -s tests -q
py tools/test/run.py --local-only
```

The boot stages need a WSL distribution with QEMU; see
[`docs/testing/README.md`](../testing/README.md).
