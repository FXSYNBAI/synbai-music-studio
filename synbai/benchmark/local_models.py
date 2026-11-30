"""Local-only model checks and a guard that disables ACE-Step auto-download.

``AceStepHandler.initialize_service`` treats the main model as missing unless
``acestep-5Hz-lm-1.7B`` exists and then downloads the full ~10 GB repository.
The benchmark must never trigger downloads, so it verifies only the components it
needs and patches the handler's download hooks for the duration of initialization.
"""

from __future__ import annotations

import importlib
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator, List, Optional, Tuple

SHARED_COMPONENTS = ("vae", "Qwen3-Embedding-0.6B")
_PATCHED_NAMES = ("ensure_main_model", "ensure_dit_model", "check_main_model_exists")


def missing_components(checkpoints_dir: Path, dit_model: str, lm_model: Optional[str]) -> List[str]:
    """Return the required component directories that are absent under ``checkpoints_dir``."""
    required = list(SHARED_COMPONENTS) + [dit_model] + ([lm_model] if lm_model else [])
    return [name for name in required if not (checkpoints_dir / name).is_dir()]


def _refuse_download(*_args: Any, **_kwargs: Any) -> Tuple[bool, str]:
    """Stand-in for ACE-Step ``ensure_*`` helpers: always refuses to download."""
    return False, "auto-download disabled by synbai (verify local checkpoints instead)"


def _assume_present(*_args: Any, **_kwargs: Any) -> bool:
    """Stand-in for ``check_main_model_exists``; callers must run ``missing_components`` first."""
    return True


@contextmanager
def block_auto_download(handler_module: Any = None) -> Iterator[None]:
    """Temporarily replace ``acestep.handler`` download hooks; always restores them."""
    module = handler_module or importlib.import_module("acestep.handler")
    saved = {name: getattr(module, name) for name in _PATCHED_NAMES}
    module.ensure_main_model = _refuse_download
    module.ensure_dit_model = _refuse_download
    module.check_main_model_exists = _assume_present
    try:
        yield
    finally:
        for name, original in saved.items():
            setattr(module, name, original)
