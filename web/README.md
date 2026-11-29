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
