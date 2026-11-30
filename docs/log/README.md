# kaos log report

`python3 -m kaos log report` collects a structured, redacted diagnostic report
for installation and physical-hardware evidence. `--report` is accepted as an
alias, so `python3 -m kaos log -report` is equivalent.

```bash
python3 -m kaos log report
python3 -m kaos log report --output ./kaos-report.json
python3 -m kaos log report --upload
python3 -m kaos log -report --upload --repo owner/repo --branch main
```

## What is collected

- UTC generation time, Python version and host system/kernel/machine details.
- Adapter detection, local KAOS config (paths redacted) and git revision.
- CPU/GPU/memory/storage evidence via `lscpu`, `lspci` or Windows CIM queries;
  no serial numbers or usernames are included.
- Platform API `capabilities`, `system_info` and `gpu` documents, with API
  failures recorded instead of aborting the report.
- The full `kaos doctor --json` result.
- Presence flags for display/session variables and, when available, sanitized
  `loginctl`, `mokutil --sb-state`, `systemctl`, `wsl.exe --version` and
  `dpkg-query` output for KAOS desktop packages.
- A redaction policy statement.

The report never contains a raw environment dump, `KAOS_GITHUB_TOKEN`, agent
audit events, journal files or arbitrary file contents. Home paths, URL user
info, `token=`/`secret=`/`password=`/`api_key=` values, bare GitHub token
patterns, `Bearer` headers and email addresses are redacted before the report
is written or uploaded.

## Upload configuration

Uploads use the GitHub Contents API and create a new file at
`issues/YYYY-MM-DD/<filename>.json` on the selected branch. Repository
selection is `--repo`, then `KAOS_ISSUES_REPO`, `KAOS_GITHUB_REPO`, the
`origin` git remote (GitHub only), and finally `c0def4ce/KAOS-OS`. Non-GitHub
remotes are ignored instead of being sent to the upload API.

| Variable | Meaning |
|---|---|
| `KAOS_GITHUB_TOKEN` | Required for `--upload`; a GitHub token with contents write access. Set it in the environment, never on the command line. |
| `KAOS_ISSUES_REPO` | `owner/name` destination override. |
| `KAOS_GITHUB_REPO` | Alternate repository override. |
| `KAOS_LOG_DIR` | Local output directory when `--output` is omitted (default `~/.config/kaos/logs`). |

Without `--upload`, the command is a local dry run and prints the path of the
report it wrote. With `--upload`, it prints the committed GitHub file URL and
commit SHA.

Uploaded reports are diagnostic evidence only. They are not release evidence;
the release gate rejects any checklist evidence path under `issues/`.
