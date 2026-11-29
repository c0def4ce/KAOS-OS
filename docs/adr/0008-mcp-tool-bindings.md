# ADR-0008: MCP tool bindings

- Status: Accepted
- Date: 2026-11-29
- Supersedes: nothing
- Related: `KAOS.txt` v0.2 section 8.4 and Phase 2

## Context

Phase 2 calls for MCP tool bindings. MCP servers advertise tools at runtime,
but that metadata is untrusted: a server can describe a tool as harmless, omit
filesystem implications, or try to influence approval behaviour. Binding MCP
tools directly into an agent would bypass the deny-by-default policy in
`kaos/ai/agent.py`.

KAOS already has an approval store, filesystem confinement, an untrusted
retrieved-content boundary and a local JSONL audit log. MCP must reuse those
controls rather than create a second permission model.

## Decision

1. MCP tools are bound over newline-delimited JSON-RPC 2.0 on stdio. HTTP/SSE
   transports are deferred.
2. `KAOS_MCP_CONFIG` points to a user-owned JSON file. It lists servers,
   commands, optional environment overrides and an explicit tool rule per tool.
3. Only configured tool rules are bound. Tools advertised by `tools/list` but
   absent from the config are ignored; configured tools missing from
   `tools/list` fail the binding closed.
4. Every MCP tool is namespaced as `mcp.<server>.<tool>` and always has
   `needs_approval=True`. A config entry cannot disable approval.
5. Filesystem scope comes from the local config rule, never from MCP metadata.
   The rule defaults to filesystem access, so confinement is fail-closed.
6. MCP tools are never callable from retrieved/untrusted content, even when
   global `allow_untrusted_tools` is enabled.
7. MCP tool calls use the existing `AgentExecutor` and are recorded in the
   local audit log. Export remains explicit and opt-in.

## Consequences

### Positive

- MCP servers cannot grant themselves permissions.
- Approvals are namespaced and survive restarts through the existing store.
- Filesystem paths are checked against the same declared directories.
- Prompt-injected content cannot reach MCP tools.

### Negative

- Each MCP tool must be configured and approved before use.
- MCP metadata alone is not enough for discovery; the user must list tools.
- The stdio transport requires local servers; remote MCP is future work.

### Neutral

- Built-in tools and MCP tools share one policy and one audit log.
- A different MCP client could replace the transport without changing policy.

## Alternatives considered

| Alternative | Why rejected |
|---|---|
| Trust `tools/list` metadata for approval and scope | Allows an untrusted server to weaken KAOS policy. |
| Run MCP servers with ambient user permissions | Bypasses filesystem confinement and auditing. |
| Add a separate MCP permission store | Creates two approval models and two audit trails. |
| HTTP/SSE first | Adds network surface before the local stdio path is proven. |

## Validation

- `kaos agent mcp-probe` connects to each configured server, runs
  `initialize`, reads `tools/list` and reports configured vs discovered tools.
- An unconfigured advertised tool is never registered.
- A configured tool missing from `tools/list` fails binding without partial
  registration.
- Unapproved MCP calls are denied and audited.
- Retrieved-content calls are denied even with `allow_untrusted_tools=true`.
- PoC record (2026-11-29): a local fake MCP stdio server was probed, approved,
  bound, executed and denied from untrusted context in WSL; both decisions
  appeared in the local audit log.
