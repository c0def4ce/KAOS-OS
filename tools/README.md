# KAOS Phase 0 tools

| Path | Purpose |
|---|---|
| `build/build-wsl.sh` | Build a `.wsl` distribution package from an Ubuntu 26.04.1 rootfs tar.gz. |
| `build/build-iso.sh` | Build a native live ISO from a staging directory, enforcing UDF for large files. |
| `build/config/` | WSL distribution config, OOBE script and Windows Terminal profile. |
| `build/assets/kaos.ico.b64` | Base64 of the minimal Start-menu icon for the PoC. |
| `doctor/kaos_doctor.py` | Platform/driver preflight, replaceable by a Platform API client. |
| `connect/validate-filesystem.sh` | Real Windows/WSL managed-lock, mixed-write and NAT loopback stress validation. |
| `connect/validate-server-profile.sh` | WSL Server service lifecycle and developer toolchain probe. |
| `connect/setup-developer-tools.sh` | Install ninja, pkg-config and rootless Podman in the disposable distro. |
| `connect/validate-developer-tools.sh` | Verify all Developer tools and run a real rootless container. |
| `connect/windows/validate-mirrored.ps1` | Temporary mirrored-mode run with automatic `.wslconfig` restore. |
| `connect/validate-mirrored.sh` | WSL-side mirrored networking probe called by the Windows harness. |
| `connect/windows/*.ps1` | Windows-side helpers used by the Connect validation. |
| `packaging/build-apt-repo.sh` | Build a GPG-signed apt repository from `.deb` files. |
| `ai/build-llama.sh` | Build pinned llama.cpp/llama-server for CPU or ROCm/HIP. |
| `desktop/build-desktop.sh` | Build minimal Qt/KF6 KAOS desktop `.deb` packages and optionally sign an apt repo. |
| `desktop/validate-wsl-profile.sh` | Validate app-level WSLg catalog, probe and native-only shell rejection. |
| `ci/validate.py` | Offline validation for specs, sources, shell scripts and pins. |
| `ci/release_gate.py` | Machine-checked release blockers and artifact checksum audit. |
| `ci/pages_workflow.py` | Static check of the single GitHub Pages workflow and its `web/` source. |
| `ci/local_artifacts.py` | Verify SHA256 of large local-only artifacts such as `kaos.wsl`. |
| `../tests/test_kaos_doctor.py` | Stdlib unit tests for the doctor checks. |

These are proof-of-concept scripts for Phase 0. They validate the decisions
in `docs/adr/` and produce artefacts that Phase 1 can consume. They are not
yet a complete installer pipeline.
