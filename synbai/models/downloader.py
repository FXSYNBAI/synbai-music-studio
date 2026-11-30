"""Verified, resumable model download: fetch to staging, verify every file, then commit.

The network layer is an injectable ``fetch(repo, remote_path, revision, local_dir, token)``
returning the downloaded file path; :func:`hf_fetch` is the real implementation.
Cancellation is checked between files; partial files stay in staging and resume later.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, List, Optional

from synbai.models.catalog import FileEntry, ModelEntry
from synbai.models.integrity import OK, check_file
from synbai.models.storage import ModelStore

Fetch = Callable[[str, str, str, Path, Optional[str]], Any]
Progress = Callable[[str, str, int, int], None]


class DownloadCancelled(RuntimeError):
    """Raised when the cancel event is set; staging is kept for resume."""


class IntegrityError(RuntimeError):
    """Raised when a downloaded file does not match the catalog checksum."""


@dataclass
class DownloadResult:
    """Summary of one model download."""

    model_id: str
    downloaded: List[str]
    skipped: int
    bytes_downloaded: int


def hf_fetch(repo: str, remote_path: str, revision: str, local_dir: Path, token: Optional[str]) -> Path:
    """Download one file at a pinned revision via huggingface_hub (resumes ``.incomplete``)."""
    from huggingface_hub import hf_hub_download

    return Path(hf_hub_download(repo_id=repo, filename=remote_path, revision=revision,
                                local_dir=str(local_dir), token=token))


def _retryable(exc: BaseException) -> bool:
    """Network/IO errors are retried; HTTP 4xx (auth, not found) are not."""
    status = getattr(getattr(exc, "response", None), "status_code", None)
    if status is not None and 400 <= int(status) < 500:
        return False
    return isinstance(exc, (OSError, ConnectionError, TimeoutError))


def with_retries(fn: Callable[[], Any], attempts: int, base_delay: float, sleep: Callable[[float], None]) -> Any:
    """Call ``fn`` with exponential backoff (base, 2*base, 4*base...) on retryable errors."""
    for attempt in range(attempts):
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001 - classified by _retryable
            if attempt == attempts - 1 or not _retryable(exc):
                raise
            sleep(base_delay * (2 ** attempt))
    raise AssertionError("unreachable")


def _stage_file(entry: ModelEntry, f: FileEntry, staging: Path, fetch: Fetch, token: Optional[str],
                attempts: int, base_delay: float, sleep: Callable[[float], None]) -> Path:
    """Ensure ``f`` is present and valid in staging; download it if needed."""
    staged = staging / entry.remote_path(f)
    if check_file(staged, f) == OK:
        return staged
    with_retries(lambda: fetch(entry.repo, entry.remote_path(f), entry.revision, staging, token),
                 attempts, base_delay, sleep)
    status = check_file(staged, f)
    if status != OK:
        staged.unlink(missing_ok=True)
        raise IntegrityError(f"{entry.id}/{f.path}: {status}")
    return staged


def download_model(
    entry: ModelEntry,
    store: ModelStore,
    fetch: Fetch = hf_fetch,
    token: Optional[str] = None,
    progress: Optional[Progress] = None,
    cancel: Optional[threading.Event] = None,
    attempts: int = 4,
    base_delay: float = 2.0,
    sleep: Callable[[float], None] = time.sleep,
) -> DownloadResult:
    """Download missing/invalid files of ``entry``; commit only after all verify.

    Raises:
        DownloadCancelled, IntegrityError, InsufficientSpaceError, or the fetch error.
    """
    final_dir, staging = store.model_dir(entry), store.staging_dir(entry)
    todo = [f for f in entry.files if check_file(final_dir / f.path, f) != OK]
    store.ensure_space(sum(f.size for f in todo))
    total, done, staged = sum(f.size for f in todo), 0, []
    for f in todo:
        if cancel is not None and cancel.is_set():
            raise DownloadCancelled(f"{entry.id}: cancelled; {len(staged)}/{len(todo)} files staged")
        staged.append((f, _stage_file(entry, f, staging, fetch, token, attempts, base_delay, sleep)))
        done += f.size
        if progress is not None:
            progress(entry.id, f.path, done, total)
    for f, path in staged:
        store.commit_file(path, final_dir / f.path)
    if staging.exists():
        store.cleanup_staging(entry)
    return DownloadResult(entry.id, [f.path for f in todo], len(entry.files) - len(todo), total)
