"""Stream verified update payloads into an atomic staging file."""

from __future__ import annotations

from collections.abc import Callable
import hashlib
from pathlib import Path
from typing import BinaryIO

from synbai.updater.manifest import Payload


def download_verified(
    payload: Payload,
    destination: Path,
    opener: Callable[[str], BinaryIO],
    chunk_size: int = 1024 * 1024,
) -> Path:
    """Download, verify size/SHA-256 and atomically publish a staging file."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_suffix(destination.suffix + ".part")
    digest, size = hashlib.sha256(), 0
    try:
        with opener(payload.url) as source, partial.open("wb") as target:
            while chunk := source.read(chunk_size):
                target.write(chunk)
                digest.update(chunk)
                size += len(chunk)
            target.flush()
        if size != payload.size or digest.hexdigest() != payload.sha256:
            raise ValueError("update payload integrity check failed")
        partial.replace(destination)
        return destination
    except Exception:
        partial.unlink(missing_ok=True)
        raise
