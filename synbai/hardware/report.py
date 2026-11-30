"""Render a hardware diagnostic record as JSON or human-readable text."""

from __future__ import annotations

import json
from typing import Any, Dict, Iterator, Tuple


def to_json(info: Dict[str, Any]) -> str:
    """Serialize the diagnostic record as stable, indented JSON."""
    return json.dumps(info, indent=2, sort_keys=True, ensure_ascii=False)


def _flatten(data: Dict[str, Any], prefix: str = "") -> Iterator[Tuple[str, Any]]:
    """Yield ``(dotted_key, value)`` pairs for nested dicts, in sorted key order."""
    for key in sorted(data):
        value = data[key]
        name = f"{prefix}{key}"
        if isinstance(value, dict):
            yield from _flatten(value, prefix=f"{name}.")
        elif isinstance(value, list):
            yield name, ", ".join(str(item) for item in value)
        else:
            yield name, value


def to_text(info: Dict[str, Any]) -> str:
    """Render the record as ``key: value`` lines, with ``n/a`` for missing values."""
    lines = ["Synbai hardware diagnostic"]
    for key, value in _flatten(info):
        shown = "n/a" if value is None else value
        lines.append(f"  {key}: {shown}")
    return "\n".join(lines)
