# Signed PoC model manifest

This directory pins the first model allowed by the ADR-0002 gate.

- Model: `Qwen/Qwen2.5-0.5B-Instruct-GGUF`, file `qwen2.5-0.5b-instruct-q4_k_m.gguf`.
- Repository revision: `9217f5db79a29953eb74d5343926648285ec7e67`.
- Blob SHA256: `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db`.
- Licence: Apache-2.0, from the pinned repository card and `LICENSE` file.
- Licence review: recorded as `true` for this local PoC by the KAOS PoC maintainer.
- Signer fingerprint: `6C5BADBCA5A8515C1ACAF7027C7901C5F0200DC8`.
- The private signing key stays outside the repository; `kaos-model-keyring.gpg` contains only the public key used for verification.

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
