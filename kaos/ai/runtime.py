"""llama.cpp runtime wrapper and VRAM preflight.

The actual llama-server binary is expected from the pinned ROCm stack. The
PoC can run without it; model loading then returns a clear unavailable error.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path

from .models import ModelRecord


class RuntimeUnavailable(Exception):
    pass


def estimate_vram_bytes(model: ModelRecord, context_length: int) -> int:
    """Rough upper-bound budget: weights + KV cache + compute buffers."""
    weights = model.size_bytes or 0
    kv_cache = context_length * 2048
    overhead = 1024**3
    return weights + kv_cache + overhead


def check_fit(gpu: dict, model: ModelRecord, context_length: int) -> tuple[bool, str]:
    required = estimate_vram_bytes(model, context_length)
    available = gpu.get("vram_free_bytes") or gpu.get("vram_total_bytes") or 0
    if not available:
        return False, "VRAM capacity is unknown"
    required_gib = required / 1024**3
    available_gib = available / 1024**3
    if required > available:
        return False, f"needs ~{required_gib:.1f} GiB, only {available_gib:.1f} GiB available"
    return True, f"needs ~{required_gib:.1f} GiB, {available_gib:.1f} GiB available"


def post_json(url: str, payload: dict, timeout: float = 60.0) -> dict:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


class LlamaCppRuntime:
    def __init__(self, binary: str | None = None, port: int = 7613) -> None:
        self.binary = binary or os.environ.get("KAOS_LLAMA_SERVER", "llama-server")
        self.port = port
        self.process: subprocess.Popen | None = None

    def available(self) -> bool:
        found = shutil.which(self.binary)
        return found is not None or Path(self.binary).exists()

    def start(
        self,
        model: ModelRecord,
        context_length: int | None = None,
        timeout: float = 30.0,
        device: str = "auto",
    ) -> None:
        if device not in ("auto", "cpu"):
            raise RuntimeUnavailable(f"unsupported device mode: {device}")
        if not model.installed or not model.installed_path:
            raise RuntimeUnavailable(f"model is not installed: {model.id}")
        if not self.available():
            raise RuntimeUnavailable(f"llama-server not found: {self.binary}")
        ctx = context_length or model.context_length
        command = [
            self.binary,
            "--host",
            "127.0.0.1",
            "--port",
            str(self.port),
            "--model",
            model.installed_path,
            "--ctx-size",
            str(ctx),
        ]
        if device == "cpu":
            command.extend(["--device", "none"])
        self.process = subprocess.Popen(command)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/health", timeout=1) as response:
                    if response.status == 200:
                        return
            except OSError:
                time.sleep(0.2)
        self.stop()
        raise RuntimeUnavailable("llama-server did not become healthy in time")

    def stop(self) -> None:
        if self.process is None:
            return
        self.process.terminate()
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.kill()
        self.process = None

    def chat(self, payload: dict) -> dict:
        return post_json(f"http://127.0.0.1:{self.port}/v1/chat/completions", payload)

    def completions(self, payload: dict) -> dict:
        return post_json(f"http://127.0.0.1:{self.port}/v1/completions", payload)
