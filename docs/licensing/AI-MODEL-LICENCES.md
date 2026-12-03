# KAOS-OS AI Model Licences

Model-specific licensing, attribution, usage restrictions and redistribution
conditions. Required by `required_licenses.txt` (Priority 2, item 10).

## Policy (ADR-0002)

1. **No model weights are bundled by default.** The image contains the
   runtime, the downloader and a signed model manifest, but not weights,
   until the gate below passes for the exact model revision.
2. A model may be bundled only if all of the following are true:
   - the licence explicitly permits redistribution of the weights;
   - attribution and NOTICE requirements are satisfied in the image;
   - the exact revision and quant file are recorded in the manifest;
   - a legal review is recorded in this document's review log.
3. Preference order for bundled weights: permissive licences first; custom
   community licences require a documented review; non-redistributable
   licences are download-only.
4. Tier B and Tier C are always download-on-demand, never bundled.
5. First-boot OOBE offers model installation with visible size, licence and
   checksum information before any download starts.

## Model register

| Model | Revision / quant | Licence | Redistributable | Bundled | Reviewed | Reviewer | Date |
|-------|------------------|---------|-----------------|---------|----------|----------|------|
| Qwen2.5-0.5B | Q4_K_M GGUF | Apache-2.0 (Qwen research) | Yes | No | No | — | — |
| Qwen2.5-14B | Q4_K_M GGUF | Qwen custom / Apache-2.0 | To verify | No | No | — | — |
| Qwen2.5-32B | Q4_K_M GGUF | Qwen custom / Apache-2.0 | To verify | No | No | — | — |

"To verify" means the licence must be checked against the exact model and
quantizer repositories before any download or bundle decision. Do not assume
every Qwen2.5 variant has the same licence.

## Review log

| Date | Model + revision | Licence | Decision | Reviewer |
|------|------------------|---------|----------|----------|
| — | — | — | Pending candidate review | — |

## Validation

- The build fails if a bundled model lacks a `licence-review` entry.
- Installability requires exact `revision` and `reviewer` fields.
- `kaos ai list` shows licence, size and checksum for every registered model.
- OOBE cannot download a model until its licence is acknowledged.

## Legal notice

Engineering policy, **not legal advice**. A lawyer must review model
licences before bundling any weights.
