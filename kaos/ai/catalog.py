"""Tier catalogue and signed-manifest gate for KAOS AI models.

The bundled catalogue is metadata only. A model becomes installable when a
GPG-signed manifest supplies its source URL, SHA256, exact revision, reviewer
and licence review. A pinned keyring is optional but recommended.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .models import ModelRecord

DEFAULT_CATALOG = Path(__file__).with_name("catalog.json")


class CatalogError(Exception):
    pass


@dataclass(frozen=True)
class CatalogEntry:
    id: str
    tier: str
    filename: str
    sha256: str
    licence: str
    source_url: str
    quantization: str
    context_length: int
    licence_review: bool = False
    size_bytes: int | None = None
    status: str = "placeholder"
    revision: str = ""
    reviewer: str = ""
    signed_at: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CatalogEntry":
        fields = {key: value for key, value in data.items() if key in cls.__dataclass_fields__}
        return cls(**fields)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


class ModelCatalog:
    def __init__(self, path: Path | str | None = None) -> None:
        self.path = Path(path or os.environ.get("KAOS_MODEL_CATALOG", DEFAULT_CATALOG))
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.version = data.get("version", "0")
        self.note = data.get("note", "")
        self.signature_detail = "unsigned PoC catalogue"
        signature = os.environ.get("KAOS_MODEL_MANIFEST_SIG", "")
        if signature:
            keyring = os.environ.get("KAOS_MODEL_MANIFEST_KEYRING") or None
            valid, detail = verify_gpg_manifest(self.path, signature, keyring)
            if not valid:
                raise CatalogError(f"manifest signature failed: {detail}")
            self.signature_detail = detail
        self._entries = {item["id"]: CatalogEntry.from_dict(item) for item in data.get("models", [])}

    def list(self, tier: str | None = None) -> list[CatalogEntry]:
        entries = list(self._entries.values())
        return [entry for entry in entries if tier is None or entry.tier == tier]

    def get(self, model_id: str) -> CatalogEntry | None:
        return self._entries.get(model_id)

    def installable(self, entry: CatalogEntry) -> tuple[bool, str]:
        missing = [
            name
            for name, value in (
                ("source_url", entry.source_url),
                ("sha256", entry.sha256),
                ("licence", entry.licence),
                ("revision", entry.revision),
                ("reviewer", entry.reviewer),
            )
            if not value
        ]
        if missing:
            return False, "manifest missing: " + ", ".join(missing)
        if not entry.licence_review:
            return False, "licence review missing (ADR-0002)"
        return True, "installable"

    def to_record(self, model_id: str) -> ModelRecord:
        entry = self.get(model_id)
        if entry is None:
            raise CatalogError(f"unknown catalogue model: {model_id}")
        ready, reason = self.installable(entry)
        if not ready:
            raise CatalogError(f"{model_id}: {reason}")
        return ModelRecord(
            id=entry.id,
            tier=entry.tier,
            filename=entry.filename,
            sha256=entry.sha256,
            licence=entry.licence,
            source_url=entry.source_url,
            quantization=entry.quantization,
            context_length=entry.context_length,
            licence_review=entry.licence_review,
            size_bytes=entry.size_bytes,
            revision=entry.revision,
            reviewer=entry.reviewer,
            signed_at=entry.signed_at,
        )


def canonical_digest(payload: dict[str, Any]) -> str:
    """Digest of the canonical JSON form used for the detached manifest check."""
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def verify_manifest(manifest_path: Path | str, signature_path: Path | str) -> tuple[bool, str]:
    """Verify a detached SHA256 digest file for a manifest.

    Retained for the early PoC. Production uses GPG detached signatures via
    ``verify_gpg_manifest`` and a pinned keyring.
    """
    manifest = Path(manifest_path)
    signature = Path(signature_path)
    if not manifest.exists() or not signature.exists():
        return False, "manifest or signature file is missing"
    actual = canonical_digest(json.loads(manifest.read_text(encoding="utf-8")))
    expected = signature.read_text(encoding="utf-8").strip().split()[0]
    if actual.lower() != expected.lower():
        return False, f"manifest digest mismatch: expected {expected}, got {actual}"
    return True, f"manifest digest OK ({actual})"


def sign_gpg_manifest(
    manifest_path: Path | str,
    signature_path: Path | str,
    key: str,
    gpg: str = "gpg",
) -> tuple[bool, str]:
    """Create an ASCII-armored detached GPG signature for a model manifest."""
    if not shutil.which(gpg):
        return False, f"{gpg} is not available"
    command = [
        gpg,
        "--batch",
        "--yes",
        "--armor",
        "--detach-sign",
        "--local-user",
        key,
        "--output",
        str(signature_path),
        str(manifest_path),
    ]
    completed = subprocess.run(command, capture_output=True, text=True, check=False)
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout).strip()
        return False, detail or "gpg signing failed"
    return True, f"manifest signed with {key}"


def verify_gpg_manifest(
    manifest_path: Path | str,
    signature_path: Path | str,
    keyring: Path | str | None = None,
    gpg: str = "gpg",
) -> tuple[bool, str]:
    """Verify a detached GPG signature, optionally against a pinned keyring."""
    if not shutil.which(gpg):
        return False, f"{gpg} is not available"
    manifest = Path(manifest_path)
    signature = Path(signature_path)
    if not manifest.exists() or not signature.exists():
        return False, "manifest or signature file is missing"

    command = [gpg, "--batch", "--no-tty", "--status-fd", "1"]
    if keyring:
        command.extend(["--no-default-keyring", "--keyring", str(keyring)])
    command.extend(["--verify", str(signature), str(manifest)])
    completed = subprocess.run(command, capture_output=True, text=True, check=False)
    output = completed.stdout + completed.stderr
    if completed.returncode != 0 or "GOODSIG" not in output:
        detail = output.strip().splitlines()
        return False, detail[-1] if detail else "gpg verification failed"

    fingerprint = ""
    for line in output.splitlines():
        if line.startswith("[GNUPG:] VALIDSIG "):
            parts = line.split()
            if len(parts) > 2:
                fingerprint = parts[2]
            break
    return True, f"GPG manifest signature OK{f' ({fingerprint})' if fingerprint else ''}"
