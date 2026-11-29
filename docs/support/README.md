# KAOS support and rollout policy (Phase 4 PoC draft)

`policy.json` is the machine-checkable draft referenced by `KAOS.txt` section
11. Run `py tools/ci/support_policy.py` to check it.

## Support window

- Baseline: Ubuntu 26.04.1 LTS.
- Standard security maintenance: until 2031-05-31.
- ESM decision deadline: 2031-01-31. ESM is not assumed.
- Point releases are adopted only after the validation matrix passes.

## Rollout

- Channels: `candidate` and `stable`.
- Only signed WSL images, apt packages and model manifests are eligible.
- Rollback retains the previous signed apt package versions and WSL image and
  reinstalls that exact artifact. The procedure is documented but not yet
  validated.
- Uninstall removes the WSL distro and Windows Terminal profile while retaining
  user data under declared managed directories. The procedure is documented but
  not yet validated.
- Telemetry is disabled by default.
- A real security contact must be configured before publication.

## Release gate

The policy is a draft with `release_ready: false`. It cannot become `published`
until rollback, uninstall and the security contact are validated. No public
rollout is authorised by this PoC.
