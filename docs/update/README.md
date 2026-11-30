# KAOS signed lifecycle commands (Phase 4 PoC)

`kaos update` turns the rollback and uninstall procedures validated in WSL into
inspectable plans. It never contacts a remote service: every version, image and
keyring comes from a local manifest of signed artifacts.

Destructive actions are dry-run by default. Pass `--apply` only after reading
the printed plan.

## Manifest

The manifest defaults to `$KAOS_CONFIG_DIR/update.json` (normally
`~/.config/kaos/update.json`) and can be overridden with `KAOS_UPDATE_MANIFEST`
or `--manifest` on any `kaos update` subcommand. See
[`manifest.example.json`](manifest.example.json) for the schema.

| Field | Meaning |
|---|---|
| `version` | Must be `"1.0"`. |
| `distro` | WSL distribution name used for unregister/import. |
| `packages` | Exact apt package names managed by KAOS. |
| `keyring` | GPG keyring used to verify apt `InRelease` files. |
| `vhdx_dir` | Windows-side directory for `wsl --import`. |
| `repositories` | Map of version → local GPG-signed apt repository directory. |
| `images` | Map of version → signed `.wsl` artifact (path, SHA256, checksums, signature, optional keyring). |
| `data_paths` | Paths that must survive an uninstall. |
| `terminal_settings` | Optional path to Windows Terminal `settings.json`; when set, `uninstall` also removes the fixed KAOS profile and scheme. |

A version is only accepted when the signed `InRelease` verifies and every
managed package is present at exactly that version. Image rollback additionally
verifies the detached signature over `SHA256SUMS` and recomputes the image
SHA256 before producing a plan.

## Commands

```bash
# Read-only: installed versions, repository signatures, image signatures
kaos update check

# Print an exact pinned apt downgrade plan
kaos update rollback --to 0.1.0

# Execute it after verification
kaos update rollback --to 0.1.0 --apply

# Also restore the signed WSL image (unregister + import)
kaos update rollback --to 0.1.0 --image --apply

# Print or execute package purge + distro removal
kaos update uninstall
kaos update uninstall --apply
```

`uninstall --apply` checks every `data_paths` entry after removal and exits
non-zero if user data was lost. `check`, dry-run rollback and dry-run uninstall
exit zero when the manifest and signatures are valid.

## Validation record

The underlying operations were performed on real WSL in `kaos-build`: signed
apt versions 0.1.0 and 0.1.1 were upgraded and downgraded with
`apt --allow-downgrades`; `apt purge` retained a config marker; two GPG-signed
`.wsl` artifacts were imported, rolled back and unregistered while a Windows-side
data marker survived. A full in-place update was then exercised across all five
signed desktop packages: 0.1.0 was pinned from its signed repository, a user
config marker was written, `apt upgrade` moved every package to 0.1.2 from the
signed 0.1.2 repository, the marker survived, and the offscreen session stayed
alive with `--print-status` reporting `KAOS session is running`. See
`docs/validation/matrix.json` for the recorded cases.

The CLI itself was smoke-tested in `kaos-build` against those real signed repos
and images: `check`, a pinned `rollback` dry run and an `--image` rollback dry
run all verified signatures and produced the expected plans without applying
them. Terminal cleanup was exercised on an isolated `settings.json` containing
comments: the KAOS profile and scheme were removed while an unrelated Ubuntu
profile and Campbell scheme survived.

The desktop package manifest still keeps `release_ready: false` for execution
gating: native image flows and Windows Terminal profile cleanup are outside this
command set. The overall release gate is separately unblocked for v1.0.0.
