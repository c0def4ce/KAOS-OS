# ADR-0002: Model licensing and ISO redistribution

- Status: Accepted
- Date: 2026-11-29
- Supersedes: nothing
- Related: `KAOS.txt` v0.2 sections 8.2, 8.3

## Context

The brief proposes baking a 4B–8B quantized assistant into the ISO or WSL
image. Model weights are distributed under licences that vary widely: some
are permissive (for example Apache-2.0 or MIT), some are copyleft, and some
are custom community licences with use, attribution or distribution
conditions. A licence that permits local use does not automatically permit
redistribution inside an operating-system image.

Ships cannot be recalled; a licence mistake in a rootfs is expensive to fix.
There is also a practical size issue: only Tier A may be bundled if the
native ISO is to stay near 9 G and fit a 16 GB USB stick.

## Decision

1. **No model weights are bundled by default.** The image contains the
   runtime, the downloader and a signed model manifest, but not weights,
   until the gate below passes for the exact model revision.
2. A model may be bundled only if all of the following are true:
   - the licence explicitly permits redistribution of the weights;
   - attribution and NOTICE requirements are satisfied in the image;
   - the exact revision and quant file are recorded in the manifest;
   - a legal review is recorded in this ADR's review log.
3. Preference order for bundled weights: permissive licences first; custom
   community licences require a documented review; non-redistributable
   licences are download-only.
4. Tier B and Tier C are always download-on-demand, never bundled.
5. First-boot OOBE offers model installation with visible size, licence and
   checksum information before any download starts.

## Consequences

### Positive

- No accidental redistribution of restricted weights.
- Smaller, faster-to-build and faster-to-download images.
- Users see the licence and size of every model they install.
- Model revisions are pinned and auditable.

### Negative

- The out-of-box experience requires a download unless a model passes the
  gate; offline installs have no local assistant until weights are supplied.
- More OOBE work: licence display, downloader and checksum enforcement.

### Neutral

- The AI provider abstraction is unaffected: bundled and downloaded models
  use the same registry and runtime path.

## Alternatives considered

| Alternative | Why rejected |
|---|---|
| Bundle the first convenient 4B model | Licence risk on an immutable image. |
| Bundle a permissive model immediately without review | Still requires revision-level verification and NOTICE handling. |
| Ship no local AI at all | Contradicts the product definition. |

## Validation

- The build fails if a bundled model lacks a `licence-review` entry.
- PoC record (2026-11-29): model catalogues can require a detached GPG
  signature via `KAOS_MODEL_MANIFEST_SIG` and an optional pinned keyring via
  `KAOS_MODEL_MANIFEST_KEYRING`; `kaos ai manifest-sign|manifest-verify` exposes
  the flow and tampering makes catalogue loading fail.
- Installability requires exact `revision` and `reviewer` fields in addition
  to the licence review flag.
- Generic system `*.bin` files (for example `/usr/lib/udev/hwdb.bin`) are not
  treated as model weights; only model-weight patterns and model directories
  trigger the gate.
- `kaos ai list` shows licence, size and checksum for every registered model.
- OOBE cannot download a model until its licence is acknowledged.
- A clean offline install still boots and runs all non-AI modules.

## Review log

| Date | Model + revision | Licence | Decision | Reviewer |
|---|---|---|---|---|
| — | — | — | Pending candidate review | — |
