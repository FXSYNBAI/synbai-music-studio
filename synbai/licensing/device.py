"""Resettable pseudonymous device identifiers without hardware fingerprinting."""

from __future__ import annotations

from pathlib import Path
import secrets


def load_or_create_device_id(path: Path) -> str:
    """Return a local random identifier, creating it atomically when absent."""
    if path.exists():
        value = path.read_text(encoding="utf-8").strip()
        if value:
            return value
    path.parent.mkdir(parents=True, exist_ok=True)
    value = secrets.token_urlsafe(24)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(value, encoding="utf-8")
    temporary.replace(path)
    return value


def reset_device_id(path: Path) -> str:
    """Replace the local pseudonymous identifier and return the new value."""
    path.unlink(missing_ok=True)
    return load_or_create_device_id(path)
