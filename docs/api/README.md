# KAOS Platform API v0

`openapi.yaml` is the frozen v0 contract between KAOS modules and the WSL /
native adapters described in `KAOS.txt` v0.2 section 4.

## Rules

1. The API binds to `127.0.0.1` only in v0. It is never exposed to the LAN.
2. Clients must call `GET /v0/capabilities` first and check the domain they
   need. An unsupported domain returns `capability_unavailable`.
3. Every operation has a versioned path prefix (`/v0`). Breaking changes
   require a new prefix, not a silent change to v0.
4. Adapters implement the same schema but may report different behaviour in
   `adapter_notes`; modules must not probe WSL or native internals.
5. Errors use the single `Error` schema with a machine-readable `code` and a
   human-readable `hint`.

## Adapter summary

| Domain | WSL adapter | Native adapter |
|---|---|---|
| services | localhost forwarding (NAT) or mirrored mode plus Hyper-V firewall | systemd socket/unit plus ufw |
| paths | `/mnt/c`, `\\wsl$`, `wslpath`, WSLENV | POSIX absolute paths |
| gpu | ROCm/HIP through WDDM, version-pinned | amdgpu plus ROCm |
| secrets | Windows Credential Manager via KAOS Connect | desktop keyring |
| display | individual apps via WSLg | full KAOS Qt session |
| lifecycle | systemd units do not keep WSL alive | normal boot/shutdown |

## Status

- Version: 0.1.0
- Frozen: 2026-11-29
- Supersedes: none
