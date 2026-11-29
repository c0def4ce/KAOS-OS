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

HIP was first validated on the available stack (ROCm 7.2.4 plus ROCDXG 1.2.0)
and then on the pinned ROCm 10.2.0 target from section 2.2 of `KAOS.txt`. The
pinned run used AMD's signed Ubuntu 26.04 repository:

```bash
curl -fsSL https://stable.repo.amd.com/rocm/gpg/packages.gpg |
  gpg --dearmor | sudo tee /etc/apt/keyrings/amdrocm.gpg > /dev/null
sudo tee /etc/apt/sources.list.d/amdrocm-stable.sources > /dev/null <<'EOF'
X-Repo-Id: amdrocm-stable
Types: deb
URIs: https://stable.repo.amd.com/rocm/core/packages/ubuntu2604/
Suites: stable
Components: main
Architectures: amd64
Signed-By: /etc/apt/keyrings/amdrocm.gpg
Enabled: yes
EOF
sudo apt-get update
sudo apt-get install -y amdrocm10.2-gfx1200 amdrocm-core-dev10.2-gfx1200

export PATH=/opt/rocm/bin:$PATH
export LD_LIBRARY_PATH=/opt/rocm/lib:${LD_LIBRARY_PATH:-}
export HSA_ENABLE_DXG_DETECTION=1
cat /opt/rocm/core-10.2/.info/version   # 10.2.0
rocminfo | grep -E 'Name:|Marketing Name:' | head -8
GPU_TARGETS=gfx1200 ./tools/ai/build-llama.sh /opt/kaos/llama-hip-10.2 hip
export KAOS_LLAMA_SERVER=/opt/kaos/llama-hip-10.2/bin/llama-server
```

`amdrocm10.2-gfx1200` supplies the runtime and tools; building llama.cpp also
needs `amdrocm-runtime-dev10.2` and the hipBLAS CMake configs pulled in by
`amdrocm-core-dev10.2-gfx1200`. ROCm 10.2 moved the version file to
`/opt/rocm/core-10.2/.info/version`; `kaos.gpu` detection accepts both layouts
and the signed package metadata.

For inference with `--device auto`, start the Platform API first so the VRAM
preflight can read `/v0/gpu`:

```bash
python3 -m kaos.platform_api.server
python3 -m kaos ai serve --id <model-id> --device auto
```

The pinned record: `rocminfo` reported `gfx1200` / RX 9060 XT, the Platform API
reported `backend=hip`, `rocm=10.2.0`, `adrenalin=26.11.2` and `supported=true`,
and `llama-server` from commit `b80ec40d090c71399d9eb42eed17f4575ddef97c`
returned exactly `GPU OK` with `finish_reason=stop` through the KAOS
OpenAI-compatible endpoint. llama.cpp assigned layer 0 to `ROCm0` but disabled
Flash Attention over K/V rows because the HIP path does not support it. The
host was Windows 26H2, so the exact Windows 25H2 pin in the spec remains
partial.

Reproduce the pinned run end to end (the build is skipped when a binary from
the pinned commit already exists):

```bash
KAOS_EVIDENCE_DIR=/tmp/kaos-rocm-evidence \
  bash tools/ai/validate-rocm.sh /opt/kaos/llama-hip-10.2
```

The script exits non-zero if the commit, health check or `GPU OK` assertion
fails, and leaves Platform API/AI logs plus GPU and completion JSON in the
evidence directory.

The build script exports `HIPCXX` and `HIP_PATH` from `hipconfig`, verifies the
checked-out commit after fetch, embeds an install RPATH and fails if
`llama-server` is not installed. On Ubuntu 26.04, the older ROCm 7.2.4
clang/lld toolchain also needed the Ubuntu 24.04 `libxml2.so.2` and
`libicuuc.so.74` compatibility libraries; that PoC workaround is not part of
the pinned 10.2 path and is not production packaging.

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
