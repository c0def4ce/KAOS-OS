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

The shipped PoC records 30 cases: 8 validated, 6 partial and 16 planned. The
validated cases cover the recorded Windows/WSL host, clean install/OOBE, WSLg
display access, the real CPU and HIP inference runs, the signed model manifest
gate and the installed licensed model. The HIP result used ROCm 7.2.4 with
ROCDXG 1.2.0 on the available Windows driver; the pinned ROCm 10.2.0 stack,
native images, network variants and update flows remain open.
