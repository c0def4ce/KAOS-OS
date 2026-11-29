# Signed PoC model manifests

This directory pins the models allowed by the ADR-0002 gate. Every manifest is
GPG-signed by the same PoC key with fingerprint
`6C5BADBCA5A8515C1ACAF7027C7901C5F0200DC8`. The private key stays outside the
repository; `kaos-model-keyring.gpg` contains only the public key used for
verification.

## Tier A — bundled assistant PoC

- Model: `Qwen/Qwen2.5-0.5B-Instruct-GGUF`, file `qwen2.5-0.5b-instruct-q4_k_m.gguf`.
- Repository revision: `9217f5db79a29953eb74d5343926648285ec7e67`.
- Blob SHA256: `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db`.
- Licence: Apache-2.0, from the pinned repository card and `LICENSE` file.
- Licence review: recorded as `true` for this local PoC by the KAOS PoC maintainer.

Verify and install:

```bash
python3 -m kaos ai manifest-verify \
  --manifest docs/ai/qwen2.5-0.5b-instruct-q4-k-m.json \
  --signature docs/ai/qwen2.5-0.5b-instruct-q4-k-m.sig \
  --keyring docs/ai/kaos-model-keyring.gpg

python3 -m kaos ai install \
  --catalog-id qwen2.5-0.5b-instruct-q4-k-m \
  --catalog docs/ai/qwen2.5-0.5b-instruct-q4-k-m.json \
  --signature docs/ai/qwen2.5-0.5b-instruct-q4-k-m.sig \
  --keyring docs/ai/kaos-model-keyring.gpg
```

The signed manifest supplies the exact URL, revision, checksum, licence and reviewer. A tampered manifest fails GPG verification before any download starts.

This exact blob was used for the CPU, ROCm 7.2.4 and pinned ROCm 10.2.0
inference runs; no model bytes or signing material changed between them. See
[`tools/ai/README.md`](../../tools/ai/README.md) for the runtime record and
[`docs/validation/matrix.json`](../validation/matrix.json) for case status.

## Tier B — downloadable quality upgrade

- Model: `bartowski/Qwen2.5-14B-Instruct-GGUF`, quantizing
  `Qwen/Qwen2.5-14B-Instruct`, file `Qwen2.5-14B-Instruct-Q4_K_M.gguf`.
- Repository revision: `05244aa5d871c661c80082a15d3bce44714d068d`.
- Blob SHA256: `e47ad95dad6ff848b431053b375adb5d39321290ea2c638682577dafca87c008`.
- Size: `8988110976` bytes; quantization `Q4_K_M`; declared context `8192`.
- Licence: Apache-2.0 from the base model card and `LICENSE`; the quantizer
  repository declares the same licence. Licence review recorded as `true` by
  the KAOS PoC maintainer.
- Manifest and signature: `qwen2.5-14b-instruct-q4-k-m.json` and
  `qwen2.5-14b-instruct-q4-k-m.sig`.

Verify, install and serve on a 16 GB GPU:

```bash
python3 -m kaos ai manifest-verify \
  --manifest docs/ai/qwen2.5-14b-instruct-q4-k-m.json \
  --signature docs/ai/qwen2.5-14b-instruct-q4-k-m.sig \
  --keyring docs/ai/kaos-model-keyring.gpg

python3 -m kaos ai install \
  --catalog-id qwen2.5-14b-instruct-q4-k-m \
  --catalog docs/ai/qwen2.5-14b-instruct-q4-k-m.json \
  --signature docs/ai/qwen2.5-14b-instruct-q4-k-m.sig \
  --keyring docs/ai/kaos-model-keyring.gpg

python3 -m kaos ai serve --id qwen2.5-14b-instruct-q4-k-m --device auto --ctx 8192
```

The download was SHA256-verified before registration. Real HIP completions
returned `TIER B OK` at both `1024` and the declared `8192` context on
`gfx1200` with layer 0 on `ROCm0`; generation was about 23 tokens/s with Flash
Attention disabled by llama.cpp on the HIP path.

## Tier C — advanced optional

- Model: `bartowski/Qwen2.5-32B-Instruct-GGUF`, quantizing
  `Qwen/Qwen2.5-32B-Instruct`, file `Qwen2.5-32B-Instruct-IQ3_XS.gguf`.
- Repository revision: `2116cbb385b8ce3a4d28cf3bf1cd2039a55821a6`.
- Blob SHA256: `bbbd396f393ce6b821b8bfe94b745f3bbcc10dd29e784e35c6d347c272ed7920`.
- Size: `13705513856` bytes; quantization `IQ3_XS`; declared context `4096`.
- Licence: Apache-2.0 from the base model card and `LICENSE`; the quantizer
  repository declares the same licence. Licence review recorded as `true` by
  the KAOS PoC maintainer.
- Manifest and signature: `qwen2.5-32b-instruct-iq3-xs.json` and
  `qwen2.5-32b-instruct-iq3-xs.sig`.

Verify and install with the same commands as Tier B, substituting the
`qwen2.5-32b-instruct-iq3-xs` id and its manifest/signature names. The 13.7 GB
blob was SHA256-verified and returned real `TIER C OK` HIP completions at both
`512` and the declared `4096` context on the 16 GB `gfx1200` card. IQ3_XS fit
entirely on the GPU with layer 0 on `ROCm0`; generation was about 17 tokens/s.
No Q4_K_M Tier C variant or layer-to-system-RAM offload preset was exercised.
