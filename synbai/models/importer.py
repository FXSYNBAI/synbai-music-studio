"""Import already-present model files (a folder or the Hugging Face cache) after verification.

Files are *copied* (sources are never modified) into staging, verified against the catalog,
then committed atomically; files that fail verification are reported and skipped.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from synbai.models.catalog import ModelEntry
from synbai.models.integrity import OK, check_file
from synbai.models.storage import ModelStore


@dataclass
class ImportResult:
    """What was imported, already present, or rejected for one model."""

    model_id: str
    imported: List[str] = field(default_factory=list)
    already_ok: List[str] = field(default_factory=list)
    rejected: List[str] = field(default_factory=list)


def import_from_dir(entry: ModelEntry, source_model_dir: Path, store: ModelStore) -> ImportResult:
    """Copy verified files of ``entry`` from ``source_model_dir`` into the store."""
    result = ImportResult(entry.id)
    final_dir, staging = store.model_dir(entry), store.staging_dir(entry)
    if Path(source_model_dir).resolve() == final_dir.resolve():
        result.already_ok = [f.path for f in entry.files if check_file(final_dir / f.path, f) == OK]
        result.rejected = [f.path for f in entry.files if f.path not in result.already_ok]
        return result
    staged = []
    for f in entry.files:
        if check_file(final_dir / f.path, f) == OK:
            result.already_ok.append(f.path)
            continue
        src = Path(source_model_dir) / f.path
        status = check_file(src, f)
        if status != OK:
            result.rejected.append(f"{f.path}:{status}")
            continue
        dst = staging / f.path
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        if check_file(dst, f) != OK:
            result.rejected.append(f"{f.path}:copy_failed")
            continue
        staged.append((f, dst))
    for f, dst in staged:
        store.commit_file(dst, final_dir / f.path)
        result.imported.append(f.path)
    if staging.exists():
        store.cleanup_staging(entry)
    return result


def hf_cache_model_dir(entry: ModelEntry, cache_dir: Optional[Path] = None) -> Path:
    """Path of ``entry`` inside a Hugging Face hub cache snapshot at the pinned revision."""
    if cache_dir is None:
        from huggingface_hub.constants import HF_HUB_CACHE

        cache_dir = Path(HF_HUB_CACHE)
    repo_dir = Path(cache_dir) / ("models--" + entry.repo.replace("/", "--"))
    snapshot = repo_dir / "snapshots" / entry.revision
    return snapshot / entry.source_subdir if entry.source_subdir else snapshot
