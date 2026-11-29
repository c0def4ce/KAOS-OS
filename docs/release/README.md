# KAOS release gate and stability audit

`checklist.json` is the machine-checkable release audit for the Phase 4 PoC.
Run:

```bash
py tools/ci/release_gate.py
py tools/ci/release_gate.py --json
```

It is also part of `py tools/ci/validate.py` as the `release-gate` check.

## Current decision

The local PoC is stable: unit tests, offline CI checks, the validation matrix,
signed manifests and the committed working tree are consistent. The checklist
encodes this as `stability.local_poc = stable` and
`stability.public_rollout = blocked`. The release gate is still **blocked** and
`release_ready` remains `false`. No public rollout is authorised.

The audit cross-checks:

- the support policy's `release_ready` value and draft status;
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
directions with `firewall=true`, then returned to default NAT. The matrix and
support policy are marked partial because the explicit firewall rule,
host-specific and native cases remain open.

## Open blockers

1. A real `security_contact` must replace the placeholder.
2. Native ISO boot, install, rollback and uninstall must be validated.
3. The exact Windows 11 25H2 host pin must be validated; this host is 26H2.
4. Mirrored mode with `firewall=true` is validated, but the explicit per-port
   firewall rule needs an elevated run, and VPN/proxy variants remain open.
5. Older WSL Store and Windows 22H2/24H2 variants cannot be reproduced here.
6. GitHub Pages enablement and repository visibility must be verified. Read-only
   checks show `gh` is unauthenticated and both the repository URL and
   `https://c0def4ce.github.io/KAOS-OS/` return 404; nothing was enabled.

Closing a blocker requires updating its evidence and the matrix, then
recomputing `artifact_checksums` and `stability.validation_matrix` in
`checklist.json`. The gate will continue to reject publication while any
blocker is open.
