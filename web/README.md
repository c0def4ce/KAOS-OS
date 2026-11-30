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
artwork, used only as unlabeled decoration in the navbar and footer. Both
derivatives normalize near-black background pixels to the site background
`#010101`; the Tailwind `kaos.bg`, `body` and scrollbar track use the same value
so image edges blend into the page without a visible seam. The hero has no ring
or border around it.

## Accuracy notes

The roadmap reflects the stage actually reached and is deliberately explicit
about its limits:

- Signed 0.1.3 Qt/KF6 packages, repository and live/desktop ISOs booted under
  QEMU with a visible KAOS window; logind session actions are CI-checked but
  were not exercised under a real session manager.
- `kaos-session` is native-only. WSL uses individual WSLg apps per ADR-0001.
- ROCm 10.2.0 was validated on `gfx1200`, but the exact Windows 11 25H2 host
  contract was not; the recorded host is 26H2.
- The matrix records 43 cases (32 validated, 5 partial, 6 planned); native
  desktop cases remain partial and those gaps are disclosed on the page.
- The support policy is published and the release gate is unblocked with
  `release_ready: true`. KAOS-OS v1.0.0 will be made public and released
  officially when the declared minimal-stability stage is reached.
- Only the validated rig is guaranteed: AMD Ryzen 5700X CPU, AMD Radeon RX
  9060 XT GPU, 32 GB RAM and 50 GB storage. Other variants remain unvalidated.

Run `py tools/ci/pages_workflow.py` to verify the deployment workflow and
`py tools/ci/validate.py` for the full offline suite.
