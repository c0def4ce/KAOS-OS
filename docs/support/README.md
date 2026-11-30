# KAOS support and rollout policy (Phase 4 PoC draft)

`policy.json` is the machine-checkable published policy. It was informed by
untracked planning notes, but the tracked JSON is authoritative and the notes
are neither bundled nor release evidence. Run `py tools/ci/support_policy.py`
to check it.

## Support window

- Baseline: Ubuntu 26.04.1 LTS.
- Standard security maintenance: until 2031-05-31.
- ESM decision deadline: 2031-01-31. ESM is not assumed.
- Point releases are adopted only after the validation matrix passes.

## Rollout

- Channels: `candidate` and `stable`.
- Only signed WSL images, apt packages and model manifests are eligible.
- Signed desktop package rollback is validated: each version is kept in its own
  GPG-signed apt repository, and `apt --allow-downgrades` restores the exact
  previous version.
- Signed WSL image rollback is validated: two `.wsl` artifacts have GPG-signed
  checksums; rollback is `wsl --unregister` followed by re-import of the exact
  previous signed image.
- Signed desktop package uninstall is validated: `apt purge` removes the
  packages while retaining user config data.
- WSL distro uninstall is validated: `wsl --unregister` removes the rootfs while
  data under declared Windows paths survives.
- Windows Terminal profile cleanup is validated: the fixed KAOS profile and
  colour scheme are removed while unrelated profiles and schemes survive.
- These procedures are exposed as dry-run-by-default `kaos update check`,
  `rollback` and `uninstall` commands driven by a local signed-artifact manifest
  (`docs/update/`).
- Native ISO boot, ext4 install, EFI boot-from-disk, image rollback, uninstall and
  a visible Qt window on guest Xvfb are validated under QEMU/OVMF; physical
  firmware, a real session manager and the full update matrix remain unvalidated.
- Telemetry is disabled by default.
- Security reports go through GitHub private vulnerability reporting at
  `https://github.com/c0def4ce/KAOS-OS/security/advisories/new`.

## Release gate

The policy is published with `release_ready: true`. Native image flows and the
remaining host/network variants are disclosed against the validated minimum rig
rather than left implicit. KAOS-OS v1.0.0 will be made public and released
officially when the declared minimal-stability stage is reached.

The machine-checkable blockers and artifact checksum audit are in
[`docs/release/`](../release/README.md) and enforced by
`py tools/ci/release_gate.py`.
