# ADR-0005: Shared-directory ownership

- Status: Accepted
- Date: 2026-11-29
- Supersedes: nothing
- Related: `KAOS.txt` v0.2 sections 1, 7.1, 7.2

## Context

The original brief promised "bidirectional NTFS/ext4 access". In practice:
Windows has no native ext4 write support; Linux NTFS writes depend on the
kernel `ntfs3` driver with its own caveats; and Microsoft recommends against
working across the two filesystems because of case-sensitivity, permissions,
symlink and metadata differences.

Unmanaged bidirectional writes are a data-corruption and support problem.
KAOS Connect needs a predictable contract that users can understand and
that the Platform API can enforce.

## Decision

1. Each directory has **one authoritative owner**:
   - `/home/<user>` is Linux-owned ext4;
   - `/mnt/c/...` is Windows-owned NTFS;
   - `/home/<user>/Shared` is the managed shared directory.
2. In a managed directory, the owner is declared explicitly at creation;
   the other side is a client. Simultaneous writes from both sides are
   prevented with advisory locks.
3. Managed directories default to Linux case-sensitivity. Windows-facing
   aliases are disabled unless explicitly enabled per directory.
4. Symlinks are Linux-native inside the shared tree; Windows `.lnk` files
   are treated as data and are not followed by Linux tools.
5. Permissions and timestamps are preserved in a sidecar manifest owned by
   KAOS Connect.
6. Writes outside managed directories are allowed but warned about in the
   UI; KAOS never claims consistency there.
7. Path translation uses `wslpath` on WSL and identity mapping on native;
   Windows clients reach Linux files through `\\wsl$`.

## Consequences

### Positive

- A single, explainable rule per directory.
- No silent conflicts from simultaneous cross-OS writes.
- Metadata and case behaviour are predictable.
- Matches Microsoft's guidance while still providing a shared workspace.

### Negative

- Users must choose an owner when creating a shared directory.
- A bidirectional sync engine is not provided in v1.
- NTFS writes from Linux remain best-effort outside managed directories.

### Neutral

- The Platform API `paths/translate` operation is the only supported way
  for KAOS modules to cross the boundary.

## Alternatives considered

| Alternative | Why rejected |
|---|---|
| True bidirectional sync engine | High complexity, conflict resolution and data-loss risk for v1. |
| Mount NTFS read-write as the primary Linux workspace | Case/permission mismatches and performance penalties. |
| Block all cross-OS access | Contradicts KAOS Connect's purpose. |

## Validation

- Creating a managed directory requires an owner choice.
- A locked file cannot be written from the other OS until the lock clears.
- A file created with mixed case is treated consistently from both sides.
- `\\wsl$` access works from File Explorer; `/mnt/c` access works from WSL.
- Documentation warns about unmanaged cross-OS writes.

The Phase 4 PoC results for these checks are recorded in
[`docs/connect/README.md`](../connect/README.md).
