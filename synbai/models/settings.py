"""Model Manager settings (storage location, offline mode). Never stores tokens."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

DEFAULT_MODELS_ROOT = Path(os.environ.get("SYNBAI_DATA_ROOT", Path(__file__).resolve().parents[2])) / "checkpoints"
ALLOWED_KEYS = {"models_root", "offline"}


def default_settings_path() -> Path:
    """``%LOCALAPPDATA%\\Synbai\\settings.json`` on Windows, ``~/.synbai/settings.json`` elsewhere."""
    base = os.environ.get("LOCALAPPDATA")
    return Path(base) / "Synbai" / "settings.json" if base else Path.home() / ".synbai" / "settings.json"


@dataclass
class ManagerSettings:
    """Persisted options: where models live and whether network access is allowed."""

    models_root: str = str(DEFAULT_MODELS_ROOT)
    offline: bool = False


def load_settings(path: Path) -> ManagerSettings:
    """Read settings; missing file or unknown keys fall back to defaults/are ignored."""
    if not Path(path).is_file():
        return ManagerSettings()
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return ManagerSettings(**{k: v for k, v in raw.items() if k in ALLOWED_KEYS})


def save_settings(path: Path, settings: ManagerSettings) -> None:
    """Write settings atomically (only the whitelisted keys)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(asdict(settings), indent=1), encoding="utf-8")
    os.replace(tmp, path)
