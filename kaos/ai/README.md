# KAOS AI (Phase 2 PoC)

| Module | Role |
|---|---|
| `catalog.json` / `catalog.py` | Tier A/B/C metadata and signed-manifest digest gate. |
| `models.py` | Versioned model registry with checksum verification. |
| `downloader.py` | Resumable HTTPS download with SHA256 verification. |
| `runtime.py` | `llama-server` wrapper and VRAM preflight. |
| `api.py` / `server.py` | OpenAI-compatible endpoint on `127.0.0.1:7612`. |
| `agent.py` | Deny-by-default tool permissions and local JSONL audit log. |

## CLI

```bash
py -m kaos ai catalog                    # list tiers; placeholders until signed
py -m kaos ai install --id tiny --url ... --sha256 ... --licence ...
py -m kaos ai list
py -m kaos ai verify --id tiny
py -m kaos ai serve --id tiny            # requires llama-server + VRAM fit
py -m kaos agent tools
py -m kaos agent approve --tool web_search
py -m kaos agent allow-dir --path ~/Shared
py -m kaos agent audit --export ./audit.jsonl
```

## Safety contract (KAOS.txt section 8.4)

- Tools are unknown until registered, and unregistered tools are denied.
- Approval is explicit and persisted in `KAOS_AGENT_POLICY`.
- Filesystem tools require a path inside a declared allowed directory.
- Text from retrieved content is wrapped by `wrap_context()` and cannot
  invoke tools unless `allow_untrusted_tools` is deliberately enabled.
- Every call, allowed or denied, is recorded locally. Export requires an
  explicit `--export` action.

## PoC limits

Catalogue entries are deliberately placeholders: no source URL, SHA256 or
licence review is invented. `verify_manifest()` checks a detached SHA256
digest, not an asymmetric signature; production must use GPG/minisign with
a pinned key. No model weights are bundled (ADR-0002).
