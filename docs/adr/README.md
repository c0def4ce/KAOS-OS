# KAOS Architecture Decision Records

Phase 0 of `KAOS.txt` v0.2 closed the six open decisions listed in section 14.
Later ADRs record decisions added during implementation. Each ADR records
context, decision, consequences and validation criteria.

| ADR | Decision | Status |
|---|---|---|
| [0001](0001-wsl-desktop-scope.md) | WSL desktop scope: app-level integration only | Accepted |
| [0002](0002-model-licensing.md) | Model licensing and ISO redistribution | Accepted |
| [0003](0003-package-format.md) | Package format: signed apt/deb repository | Accepted |
| [0004](0004-local-inference-backend.md) | Local inference backend: llama.cpp + HIP first | Accepted |
| [0005](0005-shared-directory-ownership.md) | Shared-directory ownership model | Accepted |
| [0006](0006-base-release-and-esm.md) | Base release and ESM strategy | Accepted |
| [0007](0007-desktop-licensing.md) | Desktop toolkit licensing posture | Accepted |
| [0008](0008-mcp-tool-bindings.md) | MCP tool bindings | Accepted |
| [0009](0009-upstream-plasma-binaries.md) | Native-only upstream Plasma binary channel (supersedes part of 0007) | Accepted |
| [0010](0010-native-plasma-session.md) | Native Plasma session scope (supersedes part of 0001) | Accepted |

An ADR is immutable once accepted. If a decision changes, write a new ADR
that supersedes it rather than editing this one.
