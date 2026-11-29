# Pinned llama.cpp build (ADR-0004)

`build-llama.sh` builds `llama-server` from a pinned llama.cpp commit and
installs it under a chosen prefix. It is source-only scaffolding: no source
tree, compiled binary or ROCm package is cached in this repository.

Default pin: `b80ec40d090c71399d9eb42eed17f4575ddef97c`.

## CPU fallback

```bash
sudo apt-get install -y build-essential cmake git
./tools/ai/build-llama.sh /opt/kaos/llama-cpu cpu
export KAOS_LLAMA_SERVER=/opt/kaos/llama-cpu/bin/llama-server
python3 -m kaos ai serve --id <model-id> --device cpu
```

`--device cpu` skips VRAM preflight, adds `--device none` to llama-server and
prints an explicit slow-path warning. This path was validated in WSL with the
real Qwen2.5-0.5B GGUF from `docs/ai/`.

## ROCm/HIP

The PoC validated HIP on the available WSL stack: ROCm 7.2.4 plus ROCDXG
1.2.0, with `rocminfo` reporting `gfx1200` for the RX 9060 XT. The KAOS target
stack in section 2.2 of `KAOS.txt` remains ROCm 10.2.0 and is not yet
validated.

Required host pieces:

```bash
export PATH=/opt/rocm-7.2.4/bin:$PATH
export LD_LIBRARY_PATH=/opt/rocm-7.2.4/lib:$LD_LIBRARY_PATH
export HSA_ENABLE_DXG_DETECTION=1
rocminfo | grep -E 'Name:|Marketing Name:' | head -6
GPU_TARGETS=gfx1200 ./tools/ai/build-llama.sh /opt/kaos/llama-hip hip
export KAOS_LLAMA_SERVER=/opt/kaos/llama-hip/bin/llama-server
```

For inference with `--device auto`, start the Platform API first so the VRAM
preflight can read `/v0/gpu`:

```bash
python3 -m kaos.platform_api.server
python3 -m kaos ai serve --id <model-id> --device auto
```

The build script exports `HIPCXX` and `HIP_PATH` from `hipconfig`, verifies the
checked-out commit after fetch, embeds an install RPATH and fails if
`llama-server` is not installed. On Ubuntu 26.04, the ROCm 7.2.4 clang/lld
toolchain also needs the Ubuntu 24.04 `libxml2.so.2` and `libicuuc.so.74`
compatibility libraries; this PoC workaround is not production packaging.

## Model manifests

`docs/ai/` contains the signed Apache-2.0 model manifest, detached signature,
public keyring and licence-review record for the validated model. Install it
with:

```bash
python3 -m kaos ai install \
  --catalog-id qwen2.5-0.5b-instruct-q4-k-m \
  --catalog docs/ai/qwen2.5-0.5b-instruct-q4-k-m.json \
  --signature docs/ai/qwen2.5-0.5b-instruct-q4-k-m.sig \
  --keyring docs/ai/kaos-model-keyring.gpg
```

The catalog gate still rejects unsigned or incomplete entries: a manifest must
supply an exact `revision`, `reviewer`, SHA256, source URL, licence and licence
review before a model is installable.
