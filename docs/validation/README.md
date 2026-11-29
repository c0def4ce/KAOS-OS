# KAOS validation matrix (Phase 4 PoC)

`matrix.json` is the machine-checkable form of `KAOS.txt` section 12. Each case
has an id, dimension, description, status and evidence.

- `validated`: observed on the recorded host with reproducible evidence.
- `partial`: some evidence exists, but the full case remains open.
- `planned`: defined in the spec and not yet exercised.

Run `py tools/ci/validation_matrix.py` for a summary or
`py tools/ci/validation_matrix.py --json` for the full report. The harness
checks that every required dimension is represented, ids are unique and
non-validated statuses are not silently marked as complete.

The shipped PoC records 39 cases: 21 validated, 8 partial and 10 planned. The
validated cases cover the recorded Windows/WSL host, clean install/OOBE, WSLg
display access, the real CPU and HIP inference runs, the signed model manifest
gate, the installed Tier A and downloadable Tier B and Tier C licensed models,
the signed desktop package build/install and in-place update paths, desktop
accessibility and German localisation, signed package rollback/uninstall with
data retention, signed WSL image rollback/uninstall, and Windows Terminal
profile cleanup. The earlier HIP run used ROCm 7.2.4 with ROCDXG 1.2.0; the
pinned ROCm 10.2.0 stack was then installed from AMD's signed `ubuntu2604` apt
repository and served a real `GPU OK` completion on `gfx1200` with the pinned
llama.cpp commit. The full pinned contract is still partial because the host is
Windows 26H2 rather than 25H2; native images, network variants and a real
security contact also remain open.
