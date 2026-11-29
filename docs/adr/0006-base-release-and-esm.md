# ADR-0006: Base release and ESM strategy

- Status: Accepted
- Date: 2026-11-29
- Supersedes: nothing
- Related: `KAOS.txt` v0.2 sections 2.1, 11.2, 11.3

## Context

Ubuntu 26.04 LTS was released on 23 April 2026, with a 26.04.1 point release
in August 2026. Standard security maintenance runs to May 2031; Expanded
Security Maintenance through Ubuntu Pro extends this to May 2036. AMD's
ROCm 10.2.0 matrix explicitly names Ubuntu 26.04.1 for the target GPU.

Building against the original 26.04 media would leave hardware enablement
and driver compatibility behind the point release. Assuming ESM coverage
without deciding it would leave a security gap at 2031.

## Decision

1. **Ubuntu 26.04.1 LTS is the build base** for all v1 images.
2. Point releases within 26.04.x are adopted after the validation matrix
   passes.
3. Standard maintenance to **May 2031** is the guaranteed support window.
4. ESM to May 2036 is **not assumed**. Adopting Ubuntu Pro/ESM requires a
   separate decision before May 2031, based on user need and cost.
5. The default migration plan is to the next LTS (28.04) before May 2031;
   the migration tooling is designed from the start.
6. Ongoing ROCm/driver support is re-validated for every point release and
   for any new LTS before adoption.

## Consequences

### Positive

- Builds use the release that the GPU vendor actually lists as supported.
- A defined support horizon and migration plan.
- No silent dependency on a paid subscription.

### Negative

- A mandatory migration before 2031 requires upgrade tooling and testing.
- Users needing ESM-era support must make a later decision.

### Neutral

- The Platform API abstracts kernel and driver differences, so a future LTS
  change should not require KAOS module rewrites.

## Alternatives considered

| Alternative | Why rejected |
|---|---|
| Build on original 26.04 media | Missing point-release hardware enablement; ROCm matrix names 26.04.1. |
| Adopt Ubuntu Pro/ESM from day one | Cost and dependency not justified for v1. |
| Follow interim releases | 9-month lifecycle conflicts with a stable platform. |
| Never migrate off 26.04 | Leaves the platform unsupported after May 2031. |

## Validation

- All build scripts pin 26.04.1 and record the image SHA256.
- `kaos doctor` reports the Ubuntu release and remaining support window.
- An upgrade-path test to 28.04 exists before May 2031.
- A point release is not adopted until the full validation matrix passes.
