# KAOS release gate and stability audit

`checklist.json` is the machine-checkable release audit for the Phase 4 PoC.
Run:

```bash
py tools/ci/release_gate.py
py tools/ci/release_gate.py --json
```

It is also part of `py tools/ci/validate.py` as the `release-gate` check.

## Test stage

The internal test stage `1.0.0-test.1` is documented in `docs/testing/README.md`.
`py tools/test/run.py` runs the labelled stages, saves a redacted result file and
uploads it to `test-results/`. Those uploads are never release evidence, and the
stage release in `docs/release/test-stage.json` is not public and does not change
`release_ready`.

## Local test bundle

A signed Phase 4 PoC bundle for live testing is built outside git at
`dist/test-release/`. It contains `kaos.wsl`, the generated `manifest.json`,
a source archive of the pinned commit, `BUILD-INFO.json`, `TEST-RELEASE.md`,
`SHA256SUMS`, its detached signature and a pinned public keyring. Exact hashes
are recorded in `local-artifacts.json` and verified by
`py tools/ci/local_artifacts.py` when the files are present. The bundle is
TEST-only; it does not change `release_ready` or close any blocker.

## Native work-in-progress artifacts

Signed desktop packages, the signed apt repository and local test ISOs are kept
outside git at `dist/native-desktop/`. `docs/native/README.md` records
the exact hashes and limits. Native ISO boot, ext4 install/EFI boot-from-disk,
image rollback and uninstall now have real QEMU/OVMF evidence, and a separate
desktop-test ISO mapped a nonblank visible KAOS Qt window on guest Xvfb. The
0.1.3 shell maps its session actions to logind D-Bus and CI checks the mapping,
but no privileged call was exercised under a real session manager. Physical
Secure Boot also remains unexercised, so `native-image-flows` is recorded as
mitigated by disclosure of the validated rig and published roadmap, not as a
completed validation.

## Current decision

The local PoC is stable: unit tests, offline CI checks, the validation matrix,
signed manifests, the published support policy and the committed working tree
are consistent. The public site now reflects the actual roadmap stage and the
minimum system requirements, so the checklist records
`stability.local_poc = stable` and
`stability.public_rollout = announced for v1.0.0 at minimal stability`. The
release gate is **unblocked** and `release_ready` is `true`. KAOS-OS v1.0.0 will
be made public and released officially when the declared minimal-stability
stage is reached.

The audit cross-checks:

- the support policy's `release_ready` value and published status;
- the validation matrix summary and case evidence;
- SHA256 of every signed model manifest/signature, public keyring, desktop
  manifest, licence manifest, support policy and the final `.wsl` image;
- that open blockers cannot coexist with `release_ready: true` or a published
  status;
- that evidence paths stay inside the repository.

## Validated milestone checks

Spec/ADRs, frozen Platform API v0, signed Tier A/B/C model manifests, pinned
ROCm 10.2.0 inference, signed Qt/KF6 desktop packages, dry-run lifecycle
commands, ADR-0005 one-owner Connect behaviour, default NAT, the app-level WSL
Desktop contract, the WSL Server service lifecycle and the WSL Developer profile
with a real rootless Podman container are recorded as validated. Mirrored networking also passed in both
directions with `firewall=true` and an explicit elevated per-port rule, then
returned to default NAT with the rule removed. The matrix keeps native cases
partial, while the published support policy and public roadmap disclose the
host-specific, native and VPN/proxy limits of the validated rig.

## Open blockers

1. Native ISO boot, ext4 install/EFI boot, rollback, uninstall and a visible Qt window under guest Xvfb are validated under QEMU/OVMF; logind lock/unlock commands were issued in the local Plasma pilot but no console VT transition occurred, and the full action matrix plus physical Secure Boot validation remain open.
2. The exact Windows 11 25H2 host pin must be validated; this host is 26H2.
3. VPN/proxy networking variants remain untested. Mirrored mode and its explicit
   elevated firewall rule passed and were cleaned up.
4. Older WSL Store and Windows 22H2/24H2 variants cannot be reproduced here.

GitHub private vulnerability reporting is configured, and the public site is
live at `https://c0def4ce.github.io/KAOS-OS/` from `web/` with both Actions
workflows passing; those earlier blockers are closed.

Closing a blocker requires updating its evidence and the matrix, then
recomputing `artifact_checksums` and `stability.validation_matrix` in
`checklist.json`. The gate will continue to reject publication while any
blocker is open.
