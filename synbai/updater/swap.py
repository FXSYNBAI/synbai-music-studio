"""Apply a staged directory update with one-generation rollback."""

from __future__ import annotations

from pathlib import Path
import shutil


def apply_staged_update(staged: Path, live: Path, backup: Path) -> None:
    """Swap staged content into place and restore live content on failure."""
    if not staged.is_dir() or not live.is_dir():
        raise ValueError("staged and live directories must exist")
    if backup.exists():
        shutil.rmtree(backup)
    live.replace(backup)
    try:
        staged.replace(live)
    except Exception:
        backup.replace(live)
        raise


def rollback_update(live: Path, backup: Path, failed: Path) -> None:
    """Restore the previous release while retaining failed content for audit."""
    if not live.is_dir() or not backup.is_dir() or failed.exists():
        raise ValueError("rollback paths are not in a safe state")
    live.replace(failed)
    try:
        backup.replace(live)
    except Exception:
        failed.replace(live)
        raise
