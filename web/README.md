# KAOS public website

This directory is a static site: `index.html`, `styles.css` and `script.js`.
It has no build step and can be previewed directly:

```bash
cd web
python3 -m http.server 8000
# open http://127.0.0.1:8000
```

## Deployment

`.github/workflows/jekyll-gh-pages.yml` is the single Pages deployment workflow.
It builds this directory with `actions/jekyll-build-pages@v1`
(`source: ./web`, `destination: ./_site`), uploads the artifact and deploys it
through the `github-pages` environment on pushes to `main` or manual
`workflow_dispatch`. It requests only `contents: read`, `pages: write` and
`id-token: write`.

The repository is public, Pages is enabled and `https://c0def4ce.github.io/KAOS-OS/`
serves this site. The workflow must keep `source: ./web`; the GitHub sample default of `./` publishes the repository
README instead of the KAOS site. `py tools/ci/pages_workflow.py` rejects both a
wrong source and a second deploy workflow.

## Visual assets

`assets/images/kaos_main_icon.png` is the hero image, derived from
`KAOS_main_icon.png`. `assets/images/kaos_accent.png` is the secondary supplied
artwork and is the only decorative image in the navbar and footer; the former
separate header/footer icons are no longer rendered. Both derivatives normalize
near-black background pixels to the site background `#010101`; the Tailwind
`kaos.bg`, `body` and scrollbar track use the same value so image edges blend
into the page without a visible seam. The hero has no ring or border around it.

## Accuracy notes

The roadmap reflects the stage actually reached and is deliberately explicit
about its limits:

- Signed 0.1.3 Qt/KF6 packages, repository and live/desktop ISOs booted under
  QEMU; logind session actions are CI-checked but were not exercised under a
  real session manager.
- Four local virtual profiles (baseline, lowspec, target and highspec) booted to
  the KAOS login. The highspec desktop ISO produced a nonblank 640x240 window
  capture. Those images and results are local-only and are not published.
- `kaos log report` writes a redacted diagnostic report; uploading to GitHub
  issues is explicit via `--upload` and never includes the token.
- `kaos-session` is native-only. WSL uses individual WSLg apps per ADR-0001.
- ROCm 10.2.0 was validated on `gfx1200`, but the exact Windows 11 25H2 host
  contract was not; the recorded host is 26H2.
- The matrix records 48 cases (33 validated, 5 partial, 10 planned); the native
  Plasma pilot is locally validated with a nonblank framebuffer, while all five
  stable-v1.0.0 capability planes remain planned and those gaps are disclosed;
  the Plasma plane's inputs are declared native-only, but the validated pilot
  is x11-only and no Wayland session was booted.
- The support policy is published and the release gate is unblocked with
  `release_ready: true`. KAOS-OS v1.0.0 will be made public and released
  officially when the declared minimal-stability stage is reached.
- Only the validated rig is guaranteed: CPU: AMD Ryzen 5700X, GPU: AMD Raedon
  9060 XT, RAAM: 32 GB, Storage: 50 GB. Other variants remain unvalidated.
- A versioned common package baseline is now defined in
  `docs/packaging/common-baseline.json` and consumed by both WSL and native
  image builds. It is staged as `release_ready: false`. ADR-0009 and ADR-0010
  define native-only upstream Plasma binaries and a planned second session; a
  local pilot installed and booted unmodified Plasma/KWin/SDDM on Xvfb and
  captured a nonblank framebuffer, but no KAOS Plasma package was built or
  signed and `kaos-plasma-session` remains planned.
- The intended stable v1.0.0 directions from the local planning notes are
  encoded in `docs/release/stable-v1-plan.json`: Calamares installer, Plasma,
  developer toolchains, first-boot services and media codecs are `v1.0.0` planes;
  the server hub and direct cloud transfer are `post-1.0`. The developer
  toolchain inputs are declared in the shared baseline for both adapters, but
  only the earlier Developer profile subset is validated. The Calamares inputs
  are declared native-only, with no installer built or booted. The media codec
  inputs are declared native-only, with no audio, Bluetooth or hardware-decode
  pipeline built or booted. The first-boot inputs are declared with marker and
  secret invariants, but no unit is implemented or booted. CI requires a
  backing inventory for every v1.0.0 plane. All planes are planned, and the
  untracked notes are not bundled or used as release evidence.

- The v1.0.0 progress card states that the minimal-stability gate is reached,
  while the stable v1.0.0 stage is not: all five v1.0.0 capability planes are
  still planned and the stable plan is `release_ready: false`. The full record,
  with blockers and remaining acceptance criteria, is
  `docs/release/v1-progress.md`.

Run `py tools/ci/pages_workflow.py` to verify the deployment workflow and
`py tools/ci/validate.py` for the full offline suite.
