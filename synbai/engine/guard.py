"""Block ACE-Step auto-download and verify models through the Synbai catalog.

The guard patches ``acestep.handler`` download hooks so that
``initialize_service`` never downloads the 10 GB main repo. Instead, models
are checked against the Synbai catalog and only the components needed for the
selected profile are required.
"""

from __future__ import annotations

import importlib
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator, List, Optional, Tuple

from synbai.models.catalog import Catalog, load_catalog
from synbai.models.integrity import check_file, OK

_PATCHED = ("ensure_main_model", "ensure_dit_model", "check_main_model_exists")

# Map ACE-Step component directory names to catalog model IDs.
_DIR_TO_ID = {
    "acestep-v15-turbo": "dit-turbo",
    "vae": "vae",
    "Qwen3-Embedding-0.6B": "text-encoder",
    "acestep-5Hz-lm-0.6B": "lm-0.6b",
    "acestep-5Hz-lm-1.7B": "lm-1.7b",
    "acestep-5Hz-lm-4B": "lm-4b",
    "acestep-v15-sft": "dit-sft",
    "acestep-v15-base": "dit-base",
}


class MissingModelsError(RuntimeError):
    """Raised when required models are absent and auto-download is blocked."""

    def __init__(self, missing: List[str]) -> None:
        self.missing = missing
        super().__init__(
            f"Required models not found: {', '.join(missing)}. "
            "Use the Model Manager to download them first."
        )


def required_dirs(dit_model: str, lm_model: Optional[str]) -> List[str]:
    """Return ACE-Step checkpoint directory names needed for a generation run."""
    dirs = ["vae", "Qwen3-Embedding-0.6B", dit_model]
    if lm_model:
        dirs.append(lm_model)
    return dirs


def verify_required(
    checkpoints: Path, dit_model: str, lm_model: Optional[str],
    catalog: Optional[Catalog] = None,
) -> List[str]:
    """Return directory names whose catalog verification fails or that are absent."""
    cat = catalog or load_catalog()
    missing: List[str] = []
    for dirname in required_dirs(dit_model, lm_model):
        model_id = _DIR_TO_ID.get(dirname)
        if model_id is None or model_id not in cat.models:
            if not (checkpoints / dirname).is_dir():
                missing.append(dirname)
            continue
        entry = cat.models[model_id]
        model_dir = checkpoints / entry.target_dir
        if not model_dir.is_dir():
            missing.append(dirname)
            continue
        by_name = {f.path: f for f in entry.files}
        for fe in entry.files:
            if check_file(model_dir / fe.path, fe) != OK:
                missing.append(dirname)
                break
    return missing


def _refuse(*_a: Any, **_kw: Any) -> Tuple[bool, str]:
    """Stand-in for ACE-Step download helpers."""
    return False, "auto-download blocked by Synbai guard"


def _assume_present(*_a: Any, **_kw: Any) -> bool:
    """Stand-in for check_main_model_exists (we do our own verification)."""
    return True


@contextmanager
def guarded_init(handler_module: Any = None) -> Iterator[None]:
    """Patch ACE-Step handler to block downloads during ``initialize_service``.

    Always restores originals, even on error.
    """
    mod = handler_module or importlib.import_module("acestep.handler")
    saved = {name: getattr(mod, name) for name in _PATCHED}
    mod.ensure_main_model = _refuse
    mod.ensure_dit_model = _refuse
    mod.check_main_model_exists = _assume_present
    try:
        yield
    finally:
        for name, orig in saved.items():
            setattr(mod, name, orig)
