"""Versioned model catalog: data model, JSON loading and validation."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

CATALOG_PATH = Path(__file__).with_name("catalog.json")
_REVISION_RE = re.compile(r"^[0-9a-f]{40}$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_SHA1_RE = re.compile(r"^[0-9a-f]{40}$")


class CatalogError(ValueError):
    """Raised when a catalog is malformed or not pinned."""


@dataclass(frozen=True)
class FileEntry:
    """One file of a model, relative to the model's target directory.

    ``engine_managed`` files (model .py code) are rewritten by ACE-Step at load time,
    so integrity checks only require their presence.
    """

    path: str
    size: int
    sha256: Optional[str] = None
    git_sha1: Optional[str] = None
    engine_managed: bool = False


@dataclass(frozen=True)
class ModelEntry:
    """A downloadable model component pinned to an exact repository revision."""

    id: str
    repo: str
    revision: str
    source_subdir: str
    target_dir: str
    purpose: str
    license: str
    license_url: str
    license_status: str
    redistribution: str
    vram_gib: float
    min_vram_gib: float
    files: Tuple[FileEntry, ...] = field(default_factory=tuple)
    base_models: Tuple[str, ...] = field(default_factory=tuple)

    @property
    def total_bytes(self) -> int:
        """Sum of all file sizes."""
        return sum(f.size for f in self.files)

    def remote_path(self, f: FileEntry) -> str:
        """Path of ``f`` inside the repository (prefixing ``source_subdir``)."""
        return f"{self.source_subdir}/{f.path}" if self.source_subdir else f.path


def _validate(entry: ModelEntry) -> None:
    """Raise CatalogError unless the entry is pinned and every file has a checksum."""
    if not _REVISION_RE.match(entry.revision):
        raise CatalogError(f"{entry.id}: revision must be a 40-hex commit, got {entry.revision!r}")
    if not entry.files:
        raise CatalogError(f"{entry.id}: empty file list")
    for f in entry.files:
        if f.size <= 0 or ".." in Path(f.path).parts or Path(f.path).is_absolute():
            raise CatalogError(f"{entry.id}: invalid file entry {f.path!r}")
        if not ((f.sha256 and _SHA256_RE.match(f.sha256)) or (f.git_sha1 and _SHA1_RE.match(f.git_sha1))):
            raise CatalogError(f"{entry.id}: {f.path} has no valid checksum")


def entry_from_dict(data: Dict[str, Any]) -> ModelEntry:
    """Build and validate a ModelEntry from its JSON dict."""
    files = tuple(FileEntry(**f) for f in data.get("files", []))
    entry = ModelEntry(**{**data, "files": files, "base_models": tuple(data.get("base_models", []))})
    _validate(entry)
    return entry


@dataclass(frozen=True)
class Catalog:
    """All catalog entries plus the catalog's own version string."""

    version: str
    models: Dict[str, ModelEntry]

    def get(self, model_id: str) -> ModelEntry:
        """Return the entry or raise KeyError with the known ids."""
        if model_id not in self.models:
            raise KeyError(f"Unknown model {model_id!r}; known: {sorted(self.models)}")
        return self.models[model_id]

    def to_dict(self) -> Dict[str, Any]:
        """Serialize back to the JSON layout."""
        return {"version": self.version, "models": [asdict(m) for m in self.models.values()]}


def catalog_from_dict(data: Dict[str, Any]) -> Catalog:
    """Validate a parsed catalog; duplicate ids are rejected."""
    models: Dict[str, ModelEntry] = {}
    for raw in data.get("models", []):
        entry = entry_from_dict(raw)
        if entry.id in models:
            raise CatalogError(f"duplicate model id {entry.id}")
        models[entry.id] = entry
    return Catalog(version=str(data["version"]), models=models)


def load_catalog(path: Path = CATALOG_PATH) -> Catalog:
    """Load and validate the catalog JSON file."""
    return catalog_from_dict(json.loads(Path(path).read_text(encoding="utf-8")))


def ids(catalog: Catalog) -> List[str]:
    """Model ids in catalog order."""
    return list(catalog.models)
