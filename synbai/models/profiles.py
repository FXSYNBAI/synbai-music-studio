"""Download profiles (Fast / Balanced / Maximum Quality / Custom) and compatibility.

Only Fast / 8 GB is benchmark-confirmed on the RTX 5050 (docs/synbai/CUDA_PROFILES.md);
it is the only profile preselected there.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

from synbai.models.catalog import Catalog

SHARED = ("vae", "text-encoder")


@dataclass(frozen=True)
class DownloadProfile:
    """A named set of catalog models with a minimum VRAM requirement."""

    name: str
    label: str
    models: Tuple[str, ...]
    min_vram_gib: float
    benchmark_confirmed: bool


PROFILES: Dict[str, DownloadProfile] = {
    "fast": DownloadProfile("fast", "Fast / 8 GB", ("dit-turbo", *SHARED, "lm-0.6b"), 6.0, True),
    "balanced": DownloadProfile("balanced", "Balanced", ("dit-turbo", *SHARED, "lm-1.7b"), 12.0, False),
    "max": DownloadProfile("max", "Maximum Quality", ("dit-turbo", "dit-sft", *SHARED, "lm-4b"), 20.0, False),
}


def custom_profile(model_ids: Sequence[str], catalog: Catalog) -> DownloadProfile:
    """Custom/Advanced selection; min VRAM is the largest requirement among the models."""
    entries = [catalog.get(m) for m in model_ids]
    return DownloadProfile("custom", "Custom / Advanced", tuple(model_ids),
                           max((e.min_vram_gib for e in entries), default=0.0), False)


def total_bytes(profile: DownloadProfile, catalog: Catalog) -> int:
    """Download size of a profile."""
    return sum(catalog.get(m).total_bytes for m in profile.models)


def compatibility(profile: DownloadProfile, vram_gib: float) -> Tuple[bool, str]:
    """(compatible, reason) for a GPU with ``vram_gib`` total VRAM."""
    if vram_gib >= profile.min_vram_gib:
        return True, "ok"
    return False, f"incompatible: needs >= {profile.min_vram_gib} GiB VRAM, detected {vram_gib:.2f} GiB"


def preselect(hardware: Dict[str, Any]) -> Optional[str]:
    """Benchmark-confirmed profile for this machine, or None (user must choose)."""
    from synbai.hardware import rtx5050_profile

    return "fast" if rtx5050_profile.matches(hardware) else None


def describe(catalog: Catalog, vram_gib: float) -> List[Dict[str, Any]]:
    """Rows for UI/CLI: name, label, size, compatibility and confirmation flag."""
    rows = []
    for p in PROFILES.values():
        ok, reason = compatibility(p, vram_gib)
        rows.append({"name": p.name, "label": p.label, "gb": round(total_bytes(p, catalog) / 1e9, 2),
                     "compatible": ok, "reason": reason, "benchmark_confirmed": p.benchmark_confirmed})
    return rows
