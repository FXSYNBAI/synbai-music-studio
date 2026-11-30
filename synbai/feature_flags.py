"""Feature flags for Synbai Music Studio.

All flags default to their safe value. WIP features are gated behind flags
so they never appear in the default UI. Set via environment variables or
programmatically for tests.
"""

from __future__ import annotations

import os

_TRUTHY = {"1", "true", "yes"}


def _env_bool(name: str, default: bool = False) -> bool:
    """Read an env var as a boolean."""
    return os.environ.get(name, "").lower() in _TRUTHY if os.environ.get(name) else default


SHOW_ADVANCED: bool = _env_bool("SYNBAI_SHOW_ADVANCED")
"""Expose the full ACE-Step Advanced settings panel."""

ENABLE_TRAINING: bool = _env_bool("SYNBAI_ENABLE_TRAINING")
"""Show the LoRA/LoKR training tab."""

ENABLE_CUSTOM_PROFILE: bool = _env_bool("SYNBAI_ENABLE_CUSTOM_PROFILE")
"""Allow custom download profiles beyond fast/balanced/max."""

ENABLE_BATCH: bool = _env_bool("SYNBAI_ENABLE_BATCH")
"""Allow batch sizes > 1 (hidden on 8 GB GPUs by default)."""

ENABLE_BASE_MODELS: bool = _env_bool("SYNBAI_ENABLE_BASE_MODELS")
"""Show base/SFT model options (extract, lego, complete modes)."""

ENABLE_LICENSING: bool = _env_bool("SYNBAI_ENABLE_LICENSING")
"""Enable the experimental entitlement client; disabled until live review."""
