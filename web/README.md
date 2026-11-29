# KAOS public website

This directory is a static site: `index.html`, `styles.css` and `script.js`.
It has no build step and can be previewed directly:

```bash
cd web
python3 -m http.server 8000
# open http://127.0.0.1:8000
```

## Deployment

`.github/workflows/pages.yml` uploads this directory to GitHub Pages on pushes
to `main` that touch `web/**` or the workflow, and supports manual
`workflow_dispatch`. It requests only `contents: read`, `pages: write` and
`id-token: write`, and deploys through the `github-pages` environment.

Before the site is public, the repository owner must:

1. confirm the repository visibility (unauthenticated checks currently return
   404);
2. enable GitHub Pages with **GitHub Actions** as the source;
3. allow the `github-pages` environment deployment if the repository requires
   manual approval.

No visibility or Pages setting was changed by the PoC validation.

## Accuracy notes

The roadmap is deliberately conservative:

- Qt/KF6 dependencies and minimal KAOS packages were signed, installed and
  offscreen-tested; no full native shell or Live ISO was booted.
- `kaos-session` is native-only. WSL uses individual WSLg apps per ADR-0001.
- ROCm 10.2.0 was validated on `gfx1200`, but the exact Windows 11 25H2 host
  contract was not; the recorded host is 26H2.
- The local PoC is stable and the machine-checked release gate is blocked with
  `release_ready=false`.

Run `py tools/ci/pages_workflow.py` to verify the deployment workflow and
`py tools/ci/validate.py` for the full offline suite.
