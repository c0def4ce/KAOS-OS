# kaos doctor

Standard-library preflight for the pinned KAOS stack. It prefers the
Platform API v0 (`/v0/capabilities`, `/v0/system/info`, `/v0/gpu`) and falls
back to local probes when the API is not running.

```bash
python3 tools/doctor/kaos_doctor.py
python3 tools/doctor/kaos_doctor.py --no-api --json
python3 tools/doctor/kaos_doctor.py --strict
```

Environment overrides for CI and hosts without the relevant commands:

| Variable | Meaning |
|---|---|
| `KAOS_ADAPTER` | Force `wsl` or `native` (useful in CI) |
| `KAOS_OS_RELEASE` | Ubuntu release, e.g. `26.04.1` |
| `KAOS_GPU_SUPPORTED` | `1` / `0` override for the GPU stack result |
| `KAOS_WSL_BUILD` | WSL build, e.g. `2.4.4` |
| `KAOS_WINDOWS_BUILD` | Windows display version, e.g. `25H2` |
| `KAOS_ROCM_VERSION` | ROCm version, e.g. `10.2.0` |
| `KAOS_ADRENALIN_VERSION` | Windows GPU driver, e.g. `26.11.2` |
| `KAOS_GPU_ARCH` | LLVM target, e.g. `gfx1200` |
| `KAOS_MODEL_DIR` | Directory scanned for bundled weights |
| `KAOS_LICENCE_REVIEW` | `1` to assert ADR-0002 review is present |

Exit codes: `0` when there are no failures, `1` when any check fails (or
with `--strict`, when any check warns).

`python3 -m kaos log report` embeds this JSON report, plus Platform API and
session evidence, in a redacted diagnostic log. See [`docs/log/README.md`](../../docs/log/README.md).

Checks correspond to `KAOS.txt` v0.2 sections 2.1/2.2 and ADRs 0002,
0004 and 0006.
