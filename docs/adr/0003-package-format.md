# ADR-0003: Package format

- Status: Accepted
- Date: 2026-11-29
- Supersedes: nothing
- Related: `KAOS.txt` v0.2 sections 5, 11

## Context

KAOS needs one packaging path that works in a WSL rootfs and in a native
Ubuntu ISO. The candidates are Debian packages, snaps, Flatpak and
AppImage. WSL supports systemd now, but snaps in WSL have historically had
confinement and lifecycle friction; Flatpak and AppImage add their own
runtimes and update channels; Debian packages are native to the Ubuntu base
and to the image build pipeline.

Package format also determines the update and signing story. The `.wsl`
archive is the *distribution* delivery format; it is not how individual
KAOS modules are updated after install.

## Decision

1. **Signed `.deb` packages in a GPG-signed apt repository** are the primary
   format for all KAOS modules in v1.
2. Apt repository metadata and packages are signature-verified on install
   and update.
3. Snaps, Flatpak and AppImage are not part of the v1 default image. A
   per-application exception requires a new ADR.
4. The `.wsl` file and native ISO are images built from the same package
   set, with adapters selected at first boot.
5. `wsl --update` maintains WSL itself; KAOS Core maintains the userspace
   through apt.

## Consequences

### Positive

- One package set for both targets, reproducible with Ubuntu tooling.
- Simple signing, versioning and rollback via apt.
- No extra runtime or confinement layer to debug in WSL.
- Clear ownership boundary between WSL updates and KAOS updates.

### Negative

- KAOS must maintain its own repo and signing keys.
- Desktop application updates are tied to the KAOS release cadence unless
  separate pockets are introduced later.
- Confinement is weaker than strict snap confinement; security-sensitive
  components must be sandboxed explicitly (see the AI agent boundary).

### Neutral

- Third-party applications can still be installed by users through their
  own channels; this ADR governs KAOS-owned packages only.

## Alternatives considered

| Alternative | Why rejected |
|---|---|
| Snap-only | WSL lifecycle/confinement friction; requires systemd assumptions across adapters. |
| Flatpak-only | Separate runtime and update channel; poor fit for system-level modules. |
| AppImage-only | No integrated dependency management or signing path for system modules. |
| Mixed formats from day one | Two update systems and two trust roots for v1. |

## Validation

- PoC record (2026-11-29): `tools/packaging/build-apt-repo.sh` built a signed
  repo from a real `.deb`; `apt install kaos-core` succeeded in WSL and a
  tampered `Packages` file was rejected by `apt-get update`.
- `apt install kaos-core` succeeds on both a clean WSL rootfs and native ISO.
- Signature verification fails for a tampered repo.
- `kaos update` upgrades userspace without touching the WSL build.
- A `.wsl` image and native ISO built from the same commit contain the same
  KAOS package versions.
