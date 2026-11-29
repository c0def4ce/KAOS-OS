# KAOS Connect filesystem and NAT validation (Phase 4 PoC)

This directory records the real cross-OS checks for ADR-0005 and the default
WSL networking path. The repeatable harness is
[`tools/connect/validate-filesystem.sh`](../../tools/connect/validate-filesystem.sh).

Run it inside the disposable `kaos-build` distro with this repository mounted:

```bash
bash /mnt/c/Users/321/Desktop/KAOS-OS/tools/connect/validate-filesystem.sh
```

It only writes under `/tmp/kaos-fs-stress*`,
`/mnt/c/Users/321/AppData/Local/Temp/opencode/kaos-fs-stress` and the evidence
directory. It starts the Platform API on `127.0.0.1:7610`, stops it on exit and
does not change production WSL configuration, firewall rules or any production
distro. The elevated mirrored probe temporarily adds one inbound TCP rule and
removes it during cleanup.

## Observed evidence

- Rootfs is ext4; `/mnt/c` is the `9p`/drvfs view of the NTFS C: drive.
- Managed manifests declared `linux` with case-sensitive ext4 and `windows`
  with case-insensitive drvfs. The new `--actor` option on
  `kaos connect dirs check|release` refused `linux` on the Windows-owned
  directory; a second owner lock and a lock held by PowerShell both blocked the
  Linux CLI until `release` removed `.kaos-lock`.
- PowerShell wrote `windows-to-linux payload 42`, which WSL read byte-exactly;
  WSL wrote `linux-to-windows payload 7`, which PowerShell read byte-exactly.
- `MixedCase.TXT` on drvfs was visible from WSL as `mixedcase.txt`, while ext4
  kept distinct `Case.txt` and `case.txt`. Windows also read the ext4 file
  through `\\wsl$\kaos-build\tmp\kaos-fs-stress\managed-linux\Case.txt`.
- The WSL-side client called `GET /v0/capabilities` before both path
  translations, as the API contract requires. `win32->posix` and
  `posix->win32` returned the pinned repository paths.
- With no `networkingMode` override (`mode=default-nat`), the Windows host
  reached the same loopback API at `127.0.0.1:7610` and received
  `adapter=wsl` plus the translated POSIX path. Earlier signed model downloads
  also traversed this NAT path.

The full log is persisted at
`C:\Users\321\AppData\Local\Temp\opencode\filesystem-evidence\validate.log`,
with the API log and raw translation responses beside it. These results mark
`filesystem-mnt-c`, `filesystem-managed` and `networking-nat` validated in
`docs/validation/matrix.json`.

## Server and developer profiles

[`tools/connect/validate-server-profile.sh`](../../tools/connect/validate-server-profile.sh)
exercises the WSL Server profile without host network changes. It listed the
`wsl/server` and `wsl/developer` profiles, confirmed the headless server's
`services` domain, and exposed, listed, fetched and withdrew a loopback
transient service. The adapter reported `WSL localhost forwarding (NAT); no
firewall change`. A LAN-bound request was also recorded and immediately
withdrawn; its only effect was the note
`WSL mirrored networking + Hyper-V firewall rule (applied only by the elevated
probe, then removed)`.

The server-profile probe now checks all ten tools declared by `wsl/developer`:
`python3`, `gcc`, `g++`, `cmake`, `git`, `curl`, `make`, `ninja`, `pkg-config`
and `podman`. HIP development headers were validated separately in
`kaos-rocm`. Evidence is in
`C:\Users\321\AppData\Local\Temp\opencode\server-profile-evidence\validate.log`.

[`tools/connect/setup-developer-tools.sh`](../../tools/connect/setup-developer-tools.sh)
prepared the disposable distro: it installed `ninja-build`, `pkg-config` and
`podman`, disabled two stale local apt sources whose `/tmp` trees no longer
exist, and created the rootless `kaosdev` user with subuid/subgid ranges.
[`tools/connect/validate-developer-tools.sh`](../../tools/connect/validate-developer-tools.sh)
then confirmed `ROOTLESS_OK user=kaosdev`, pulled
`docker.io/library/alpine:latest` and ran a real `KAOS_CONTAINER_OK` payload.
Podman logged a harmless warning that `/` is not a shared mount; the container
still executed successfully. Evidence is in
`C:\Users\321\AppData\Local\Temp\opencode\developer-evidence\validate.log`.
This marks `target-wsl-developer` validated.

## Mirrored networking

[`tools/connect/windows/validate-mirrored.ps1`](../../tools/connect/windows/validate-mirrored.ps1)
temporarily writes `%USERPROFILE%\.wslconfig` with:

```ini
[wsl2]
networkingMode=mirrored
firewall=true
```

It shuts WSL down, warms `kaos-build`, runs
[`tools/connect/validate-mirrored.sh`](../../tools/connect/validate-mirrored.sh),
then restores the original configuration (or removes `.wslconfig` when none
existed), shuts WSL down again and re-warms `kaos-build`. The final run restored
a clean, absent `.wslconfig` and left no listener on port 17620.

In mirrored mode:

- the Platform API started on `127.0.0.1:7610` and reported `adapter=wsl`;
- WSL reached a Windows `http.server` listener through `127.0.0.1:17620` and
  read `KAOS_MIRROR_HOST_OK` (the direct host IP was blocked by Windows
  Firewall, while the mirrored localhost route worked);
- the Windows host reached the WSL API with
  `HOST_API_OK adapter=wsl mode=mirrored translated=/mnt/c/Users/321/Desktop/KAOS-OS`;
- an elevated orchestrator run added an explicit inbound TCP 17620 rule with
  `FIREWALL_RULE_ADDED name="KAOS PoC mirrored probe" port=17620`, then both
  directions passed and cleanup removed the rule.

After restoration the rule was absent, no listener remained on 17620,
`.wslconfig` was absent, and the host API check passed again with
`HOST_API_OK adapter=wsl mode=default-nat translated=/mnt/c/Users/321/Desktop/KAOS-OS`.
Evidence is in
`C:\Users\321\AppData\Local\Temp\opencode\mirrored-evidence\validate.log` and
`C:\Users\321\AppData\Local\Temp\opencode\firewall-evidence\validate.log` plus
its `orchestrator.log`. This marks `networking-mirrored` validated; VPN/proxy
variations remain planned.

## Limits

- The lock is advisory. A process can ignore it by writing directly outside
  KAOS; v1 does not provide mandatory locking, conflict resolution or sync.
- Windows-facing aliases are disabled unless a managed directory is created
  with `--case-insensitive`; the drvfs test used that explicit setting.
- Native internal ext4 and VPN/proxy variations remain separate open cases.
  The elevated per-port firewall probe was applied and removed successfully.
- `validate-filesystem.sh` and `validate-server-profile.sh` apply no firewall,
  systemd or `.wslconfig` change. Only the dedicated mirrored harness writes a
  temporary `.wslconfig`, and it restores the original state in `finally`.
