"""Test doubles for the Model Manager: tiny in-memory catalog and a fake HF file server."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from synbai.models.catalog import Catalog, FileEntry, ModelEntry

REV = "a" * 40
FILES: Dict[str, bytes] = {
    "model.safetensors": b"weights-" * 64,
    "config.json": b'{"x": 1}\n',
    "modeling_x.py": b"print('engine managed')\n",
}


def _git_sha1(data: bytes) -> str:
    """Git blob id of ``data``."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def make_entry(model_id: str = "m1", subdir: str = "sub", files: Optional[Dict[str, bytes]] = None) -> ModelEntry:
    """ModelEntry whose checksums match ``files`` (LFS-style sha256 for .safetensors)."""
    files = files or FILES
    entries = tuple(
        FileEntry(path=name, size=len(data),
                  sha256=hashlib.sha256(data).hexdigest() if name.endswith(".safetensors") else None,
                  git_sha1=None if name.endswith(".safetensors") else _git_sha1(data),
                  engine_managed=name.endswith(".py"))
        for name, data in files.items()
    )
    return ModelEntry(id=model_id, repo="org/repo", revision=REV, source_subdir=subdir, target_dir=f"{model_id}-dir",
                      purpose="test", license="mit", license_url="https://example.invalid/lic",
                      license_status="test", redistribution="test", vram_gib=1.0, min_vram_gib=0.0, files=entries)


def make_catalog(*entries: ModelEntry) -> Catalog:
    """Catalog holding the given entries (default: one entry ``m1``)."""
    entries = entries or (make_entry(),)
    return Catalog(version="test", models={e.id: e for e in entries})


class FakeHub:
    """Serves ``FILES`` like hf_hub_download: writes ``local_dir/remote_path`` and returns it.

    ``fail_times`` makes the first N calls raise OSError; ``corrupt`` serves bad bytes;
    ``calls`` records (remote_path, revision, token).
    """

    def __init__(self, files: Optional[Dict[str, bytes]] = None, fail_times: int = 0,
                 corrupt: Tuple[str, ...] = (), error: Optional[BaseException] = None):
        self.files = files or FILES
        self.fail_times, self.corrupt, self.error = fail_times, corrupt, error
        self.calls: List[Tuple[str, str, Optional[str]]] = []

    def __call__(self, repo: str, remote_path: str, revision: str, local_dir: Path, token: Optional[str]) -> Path:
        """Simulate one file download."""
        self.calls.append((remote_path, revision, token))
        if self.error is not None:
            raise self.error
        if self.fail_times > 0:
            self.fail_times -= 1
            raise OSError("simulated connection reset")
        name = remote_path.split("/")[-1]
        data = b"corrupted" if name in self.corrupt else self.files[name]
        out = Path(local_dir) / remote_path
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
        return out
