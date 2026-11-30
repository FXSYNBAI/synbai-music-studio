"""On-disk layout for models: final dirs, staging, atomic commits and safe deletion.

Layout stays compatible with ACE-Step: ``<root>/<target_dir>/...`` (root defaults to
the project ``checkpoints`` directory). Staging lives in ``<root>/.synbai-staging``
so it never collides with other installers' ``.staging`` folders.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Callable

from synbai.models.catalog import ModelEntry

STAGING_NAME = ".synbai-staging"
SPACE_MARGIN_BYTES = 512 * 1024 * 1024


class InsufficientSpaceError(OSError):
    """Raised when the target volume lacks space for a download."""


class UnsafePathError(ValueError):
    """Raised when a delete would touch a path outside the managed root."""


class ModelStore:
    """Filesystem operations rooted at ``root`` (all paths resolved and contained)."""

    def __init__(self, root: Path, free_bytes: Callable[[Path], int] = lambda p: shutil.disk_usage(p).free):
        self.root = Path(root).resolve()
        self._free_bytes = free_bytes

    def model_dir(self, entry: ModelEntry) -> Path:
        """Final directory of a model."""
        return self.root / entry.target_dir

    def staging_dir(self, entry: ModelEntry) -> Path:
        """Revision-specific staging directory (resumable across runs)."""
        return self.root / STAGING_NAME / f"{entry.id}-{entry.revision[:12]}"

    def ensure_space(self, needed_bytes: int) -> None:
        """Raise InsufficientSpaceError unless ``needed_bytes`` + margin is free."""
        self.root.mkdir(parents=True, exist_ok=True)
        free = self._free_bytes(self.root)
        if free < needed_bytes + SPACE_MARGIN_BYTES:
            raise InsufficientSpaceError(f"need {needed_bytes + SPACE_MARGIN_BYTES} bytes, {free} free on {self.root}")

    def commit_file(self, staged: Path, final: Path) -> None:
        """Atomically move a verified staged file into place (same volume ``os.replace``)."""
        final.parent.mkdir(parents=True, exist_ok=True)
        os.replace(staged, final)

    def _contained(self, path: Path) -> Path:
        """Resolve ``path`` and ensure it is strictly inside the root."""
        resolved = Path(path).resolve()
        if resolved == self.root or self.root not in resolved.parents:
            raise UnsafePathError(f"refusing to delete {resolved} (outside {self.root})")
        return resolved

    def safe_rmtree(self, path: Path) -> bool:
        """Delete a directory inside the root; returns False if it did not exist."""
        target = self._contained(path)
        if not target.exists():
            return False
        shutil.rmtree(target)
        return True

    def remove_model(self, entry: ModelEntry) -> bool:
        """Delete a model's final directory and its staging leftovers."""
        removed = self.safe_rmtree(self.model_dir(entry))
        self.safe_rmtree(self.staging_dir(entry))
        return removed

    def cleanup_staging(self, entry: ModelEntry) -> None:
        """Remove a model's staging directory after a successful commit."""
        self.safe_rmtree(self.staging_dir(entry))
