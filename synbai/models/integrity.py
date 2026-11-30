"""File and model integrity checks against catalog checksums."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

from synbai.models.catalog import FileEntry, ModelEntry

CHUNK = 1 << 20
OK, MISSING, SIZE_MISMATCH, HASH_MISMATCH = "ok", "missing", "size_mismatch", "hash_mismatch"


def sha256_file(path: Path) -> str:
    """SHA-256 hex digest of a file, streamed in 1 MiB chunks."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(CHUNK), b""):
            h.update(chunk)
    return h.hexdigest()


def git_blob_sha1(path: Path) -> str:
    """Git blob id (sha1 of ``b"blob <size>\\0" + content``) for small non-LFS files."""
    data = Path(path).read_bytes()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def check_file(path: Path, entry: FileEntry) -> str:
    """Return OK / MISSING / SIZE_MISMATCH / HASH_MISMATCH for one file."""
    if not path.is_file():
        return MISSING
    if entry.engine_managed:
        return OK
    if path.stat().st_size != entry.size:
        return SIZE_MISMATCH
    actual = sha256_file(path) if entry.sha256 else git_blob_sha1(path)
    return OK if actual == (entry.sha256 or entry.git_sha1) else HASH_MISMATCH


@dataclass
class ModelReport:
    """Per-file verification outcome for one model directory."""

    model_id: str
    problems: List[str] = field(default_factory=list)
    checked: int = 0

    @property
    def ok(self) -> bool:
        """True when every catalog file is present and valid."""
        return not self.problems

    def bad_files(self) -> List[str]:
        """Relative paths of files that need (re)download."""
        return [p.split(":", 1)[0] for p in self.problems]


def verify_model(model_dir: Path, entry: ModelEntry) -> ModelReport:
    """Check every catalog file of ``entry`` under ``model_dir``."""
    report = ModelReport(entry.id)
    for f in entry.files:
        status = check_file(model_dir / f.path, f)
        report.checked += 1
        if status != OK:
            report.problems.append(f"{f.path}:{status}")
    return report
