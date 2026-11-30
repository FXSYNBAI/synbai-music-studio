"""Generate release checksums and a minimal Python SBOM inventory."""

from __future__ import annotations

import hashlib
from importlib import metadata
import json
from pathlib import Path
from typing import Iterable


def sha256_file(path: Path) -> str:
    """Return a streaming SHA-256 digest for one release artifact."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def write_checksums(paths: Iterable[Path], output: Path) -> None:
    """Write stable GNU-style SHA-256 lines sorted by filename."""
    lines = [f"{sha256_file(path)} *{path.name}" for path in sorted(paths)]
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")


def python_sbom() -> dict:
    """Return deterministic installed Python package metadata for review."""
    packages = []
    for distribution in metadata.distributions():
        name = distribution.metadata.get("Name")
        if name:
            packages.append({
                "name": name,
                "version": distribution.version,
                "license": distribution.metadata.get("License", "UNKNOWN"),
            })
    return {"schema": "synbai-python-sbom-v1", "packages": sorted(
        packages, key=lambda item: item["name"].lower()
    )}


def write_sbom(output: Path) -> None:
    """Write the developer-runtime SBOM; final staging must be rescanned."""
    output.write_text(json.dumps(python_sbom(), indent=2), encoding="utf-8")
