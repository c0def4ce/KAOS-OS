# ADR-0004: Local inference backend

- Status: Accepted
- Date: 2026-11-29
- Supersedes: nothing
- Related: `KAOS.txt` v0.2 sections 2.2, 8

## Context

KAOS AI must run local GGUF models on both targets. The documented hardware
path is an RX 9060 XT 16 GB with ROCm 10.2.0 under WSL2, which requires a
pinned combination of Ubuntu 26.04.1, Windows 11 25H2 and Adrenalin 26.11.2.
Windows-native options such as DirectML exist but would create a second
runtime, second quant behaviour and second set of model validation.

The provider abstraction in the spec allows more than one backend later;
this ADR chooses the first one to ship.

## Decision

1. **llama.cpp / llama-server with the ROCm HIP backend** is the primary
   local inference runtime for both WSL and native Linux.
2. The Windows-native DirectML/ONNX Runtime path is deferred; the provider
   interface is designed to accept it without changing consumers.
3. All local models are GGUF, registered through a signed manifest with
   checksum, revision and licence metadata.
4. The local endpoint is OpenAI-compatible and binds to `127.0.0.1` by
   default; remote providers are opt-in.
5. A VRAM preflight via `GET /v0/gpu` is mandatory before loading a model;
   context length is reduced or the load is refused rather than overcommitting.
6. CPU fallback is available with an explicit performance warning.

## Consequences

### Positive

- One runtime and one quant behaviour across targets.
- Direct use of ROCm's supported WSL2 path for the target GPU.
- OpenAI-compatible endpoint simplifies desktop and agent integration.
- Model switching happens through one registry.

### Negative

- The pinned ROCm/Windows/driver stack must be checked and reported.
- Users on older Windows builds or unsupported GPUs fall back to CPU.
- HIP builds add CI complexity for both targets.

### Neutral

- Remote providers are unaffected: they implement the same provider
  interface but do not use the local runtime.

## Alternatives considered

| Alternative | Why rejected |
|---|---|
| DirectML first | Second runtime and different quant behaviour; ROCm WSL support is the documented target path. |
| Vulkan first | Broader hardware support but weaker alignment with the pinned AMD stack. |
| CPU only | Fails the quality-tier requirement. |
| Custom inference engine | Unnecessary engineering cost; llama.cpp is the de facto GGUF runtime. |

## Validation

- PoC record (2026-11-29): the RX 9060 XT is enumerated on Windows and
  `/dev/dri/card0` plus `renderD128` are visible inside WSL. ROCm and
  `llama-server` are not installed yet, so no HIP inference result is claimed.
- `tools/ai/build-llama.sh` pins llama.cpp to commit
  `b80ec40d090c71399d9eb42eed17f4575ddef97c` and supports CPU and ROCm/HIP
  builds without caching source or binaries in this repository.
- `kaos ai serve --device cpu` skips VRAM preflight, passes `--device none`
  to llama-server and prints an explicit performance warning.
- PoC record (2026-11-29): the OpenAI-compatible endpoint was smoke-tested in
  WSL with a local fake llama-server stub. `/v1/health`, `/v1/models` and
  `/v1/chat/completions` responded correctly. This validates the KAOS wrapper,
  not real inference or ROCm.
- Tier A/B/C models load through the same registry on WSL and native Linux.
- `kaos doctor` reports driver, ROCm and WSL versions and fails clearly on
  an unsupported combination.
- A request to load a Tier C model with insufficient VRAM is refused with
  an actionable message.
- The local endpoint is unreachable from another host by default.
