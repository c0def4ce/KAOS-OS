# KAOS test stage 1.0.0-test.1: how to boot KAOS and run the tests

This is the internal test stage for KAOS-OS 1.0.0. It is not a public release.
One command runs every test stage, writes a redacted result file, and uploads
that file to the repository, so each run is recorded without extra steps.

## What you need

- Windows 11 with WSL 2.4.4 or newer (`wsl --version`).
- Python 3.12 (the `py` launcher is enough).
- Git, and a clone of this repository.
- Optional, for the boot stages: a WSL distribution with QEMU installed, and
  the local images in `dist/`. They are never committed.
- Optional, for the automatic upload: a GitHub token with **Contents: write** on
  the repository, saved as the user environment variable `KAOS_GITHUB_TOKEN`.

Set the token once, in PowerShell, replacing the placeholder with your token:

```powershell
[Environment]::SetEnvironmentVariable('KAOS_GITHUB_TOKEN', '<your token>', 'User')
```

Open a new terminal afterwards. Never paste the token into a file or a command
you share. KAOS reads it from the environment and does not print it.

## 1. Run the test stage

From the repository root:

```powershell
py tools/test/run.py
```

That runs every stage, prints a summary, saves the result file to
`dist/test-results/`, and uploads it to `test-results/YYYY-MM-DD/` in the
repository. Upload is the last step of the command, so you do not need a second
command.

Other useful forms:

```powershell
py tools/test/run.py --list                       # show the stages
py tools/test/run.py --stages static,unit         # run only some stages
py tools/test/run.py --local-only                 # run and keep results on this PC
```

Exit codes: `0` passed, `1` a stage failed, `2` upload skipped because
`KAOS_GITHUB_TOKEN` is not set, `3` the upload failed. A failed or skipped
upload never throws away the local result file.

## Stages and labels

| Label | Stage | What it checks | Runs |
| --- | --- | --- | --- |
| T0 static | `static` | Specs, ADRs, licences, release gate, syntax | in parallel |
| T1 unit | `unit` | Unit tests for every module | in parallel |
| T2 clean export | `export` | Committed HEAD in an empty folder: validate and unit tests | in parallel |
| T3 local artifacts | `artifacts` | Local images match their recorded SHA256 | in parallel |
| T4 boot live | `boot-live` | Live ISO boots under QEMU and reports the shell smoke test | one at a time |
| T5 boot desktop | `boot-desktop` | Desktop-test ISO shows a visible KAOS Qt window | one at a time |
| T6 boot plasma pilot | `boot-plasma` | Plasma pilot ISO reaches an upstream X11 session | one at a time |

Light stages (T0 to T3) run at the same time. Boot stages (T4 to T6) run one at
a time, because QEMU is CPU-heavy and parallel boots would slow each other down
and cause false timeouts. The two lanes also run side by side, so the whole run
takes about as long as the longer lane.

A stage shows as `SKIP`, not `FAIL`, when something it needs is missing on this
PC. The reason is printed, for example "local image absent" or "set
KAOS_TEST_WSL_DISTRO". A skip never hides a failure.

## Why the run is quicker than before

- **Light stages run together.** Static checks, unit tests, the clean export and
  the artifact check are independent, so they run side by side.
- **Image hashes are computed once per run.** Several checks used to re-read the
  multi-gigabyte images in `dist/`. The unit tests for the release gate now take
  about 5 seconds instead of about 50.
- **CI was left as it is.** GitHub's `KAOS validation` workflow already takes
  about 8 seconds. Splitting it into more jobs would add more setup time than it
  saves, so the extra work stays local.
- **Nothing was dropped.** Each stage still runs its full check.

## 2. Boot KAOS

### WSL (the everyday test)

The bundled image is in `dist/test-release/kaos.wsl`. It was built from commit
`ab65f2b`, so rebuild it for newer changes.

```powershell
wsl --install --from-file C:\Users\321\Desktop\KAOS-OS\dist\test-release\kaos.wsl
wsl -d kaos --exec kaos doctor
```

`kaos doctor` checks the platform and prints a PASS, WARN or FAIL for each item.

If a `kaos` distribution already exists and you want to keep it, import the
image under a different name instead:

```powershell
wsl --import kaos-test C:\WSL\kaos-test C:\Users\321\Desktop\KAOS-OS\dist\test-release\kaos.wsl --version 2
wsl -d kaos-test --exec kaos doctor
```

### Native ISO under QEMU (for the boot stages)

The boot stages boot the ISOs headless and check the result automatically. To
watch a boot yourself, use the same QEMU settings from a WSL distribution that
has QEMU (for example `sudo apt install qemu-system-x86`):

```bash
qemu-system-x86_64 -machine pc,accel=tcg -m 4096 -smp 4 \
  -cdrom dist/native-desktop/kaos-26.04.1-desktop-test.iso \
  -boot d -serial stdio -display none
```

Use `-display gtk` instead of `-display none` to see the screen. The serial
output shows the boot messages.

## 3. Boot stages on Windows

The boot stages run inside a WSL distribution that has QEMU. Name it once:

```powershell
$env:KAOS_TEST_WSL_DISTRO = 'kaos-build'
py tools/test/run.py --stages boot-live,boot-desktop,boot-plasma
```

Each boot stage has a timeout: the live stage about 25 minutes, the desktop stage
30 minutes and the Plasma stage 35 minutes. TCG boots are slow on a loaded
machine. `KAOS_BOOT_TIMEOUT` (seconds) changes the limit inside each verifier.
Keep it below the stage timeout in `docs/testing/stages.json`, or the runner
stops the stage first.

## Reading the results

The summary looks like this:

```text
[PASS] T0 static: Specs, ADRs, licences, release gate and syntax [7.5s]
[SKIP] T4 boot live: ... (set KAOS_TEST_WSL_DISTRO to a WSL distribution that has qemu-system-x86_64)
Overall: pass-with-skips  (7.6s wall time)
```

`Overall` is one of:

- `pass`: every stage passed.
- `pass-with-skips`: nothing failed, but some stages were skipped.
- `fail`: at least one stage failed. Its last output lines are in the result
  file under `stages[].output_tail`.

The result file is `dist/test-results/kaos-test-<run id>.json`. It contains the
release, the commit, whether the tree had uncommitted changes, the host type,
each stage's status and timing, and the redacted output tail. It does not
contain environment variables, your token or your home folder path.

## Where uploads go

Results are uploaded to `test-results/YYYY-MM-DD/kaos-test-<run id>.json` on
the `main` branch. Uploaded test results are records of what was run. They are
**never** release evidence: the release gate rejects them, the same as uploaded
diagnostic reports.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `Upload not done: set KAOS_GITHUB_TOKEN` | Set the token (see the top of this page). On Windows the runner also reads the user-scope value, so a restarted terminal is not needed. Your result file is still saved locally. |
| `Upload failed: ... HTTP 401` or `403` | The token is wrong or lacks Contents: write on the repository. |
| `Upload failed: ... HTTP 422` | A result with the same run id already exists. Run again to get a new run id. |
| `T0 static` fails with a checksum message | A tracked file changed without updating `docs/release/checklist.json`. Update the checksum, then run again. |
| `T1 unit` fails | Run `py -m unittest discover -s tests` for the full traceback. |
| `set KAOS_TEST_WSL_DISTRO` skip | Set the variable to a distribution that has QEMU. |
| `local image absent` skip | The image is not built on this PC, which is normal for a clean clone. |
| A boot stage times out | Run it alone with `--stages boot-live`. Close other heavy programs first. |

## Limits

These stages do not cover physical hardware, Secure Boot, Wayland, the full
logind console matrix, or the older WSL and Windows versions. Those are tracked
as open or mitigated blockers in `docs/release/checklist.json`.
