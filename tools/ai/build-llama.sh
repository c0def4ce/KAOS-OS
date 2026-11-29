#!/usr/bin/env bash
# Build a pinned llama.cpp/llama-server for KAOS (ADR-0004).
# Usage: build-llama.sh <prefix> [cpu|hip]
set -euo pipefail

usage() {
    cat <<EOF
Usage: $(basename "$0") <prefix> [cpu|hip]

Builds llama-server from a pinned llama.cpp commit and installs it under
<prefix>/bin. Mode defaults to cpu. HIP mode requires ROCm and uses GPU_TARGETS
from the environment (detect it with: rocminfo | grep gfx | head -1).

Environment overrides:
  LLAMA_COMMIT, LLAMA_REPO, LLAMA_BUILD_JOBS, GPU_TARGETS, HIPCXX, HIP_PATH
EOF
}

die() { echo "ERROR: $*" >&2; exit 1; }

PREFIX="${1:-}"
MODE="${2:-cpu}"
COMMIT="${LLAMA_COMMIT:-b80ec40d090c71399d9eb42eed17f4575ddef97c}"
REPO="${LLAMA_REPO:-https://github.com/ggml-org/llama.cpp.git}"
JOBS="${LLAMA_BUILD_JOBS:-$(nproc 2>/dev/null || echo 2)}"

[[ -n "$PREFIX" ]] || { usage; die "install prefix is required"; }
case "$MODE" in
    cpu|hip) ;;
    *) usage; die "mode must be cpu or hip" ;;
esac

for tool in git cmake nproc; do
    command -v "$tool" >/dev/null 2>&1 || die "missing required tool: $tool"
done

SOURCE="$PREFIX/src/llama.cpp"
BUILD="$PREFIX/build/llama-$MODE-${COMMIT:0:12}"
mkdir -p "$PREFIX/src" "$PREFIX/build"

if [[ ! -d "$SOURCE/.git" ]]; then
    echo "[1/5] Fetching llama.cpp source"
    git clone "$REPO" "$SOURCE"
else
    echo "[1/5] Updating existing llama.cpp source"
fi

echo "[2/5] Pinning source to $COMMIT"
git -C "$SOURCE" fetch --depth 1 origin "$COMMIT"
git -C "$SOURCE" checkout --detach "$COMMIT"
ACTUAL="$(git -C "$SOURCE" rev-parse HEAD)"
[[ "$ACTUAL" == "$COMMIT" ]] || die "source pin mismatch: expected $COMMIT, got $ACTUAL"

CMAKE_ARGS=(
    -S "$SOURCE"
    -B "$BUILD"
    -DCMAKE_BUILD_TYPE=Release
    -DCMAKE_INSTALL_PREFIX="$PREFIX"
    -DCMAKE_INSTALL_RPATH="$PREFIX/lib"
    -DCMAKE_BUILD_RPATH="$PREFIX/lib"
    -DCMAKE_INSTALL_RPATH_USE_LINK_PATH=ON
)

if [[ "$MODE" == "cpu" ]]; then
    echo "[3/5] Configuring CPU backend"
    CMAKE_ARGS+=(-DGGML_HIP=OFF)
else
    echo "[3/5] Configuring ROCm/HIP backend"
    command -v hipconfig >/dev/null 2>&1 || die "hipconfig not found; install ROCm first"
    export HIPCXX="${HIPCXX:-$(hipconfig -l)/clang}"
    export HIP_PATH="${HIP_PATH:-$(hipconfig -R)}"
    CMAKE_ARGS+=(-DGGML_HIP=ON)
    if [[ -n "${GPU_TARGETS:-}" ]]; then
        CMAKE_ARGS+=(-DGPU_TARGETS="$GPU_TARGETS")
    else
        echo "WARNING: GPU_TARGETS is unset; llama.cpp will detect local GPUs at build time"
    fi
fi

echo "[4/5] Building with $JOBS jobs"
cmake "${CMAKE_ARGS[@]}"
cmake --build "$BUILD" --config Release --parallel "$JOBS"

echo "[5/5] Installing to $PREFIX"
cmake --install "$BUILD" --config Release
[[ -x "$PREFIX/bin/llama-server" ]] || die "llama-server was not installed"
"$PREFIX/bin/llama-server" --version || true
echo "Built: $PREFIX/bin/llama-server (commit $ACTUAL, mode $MODE)"
