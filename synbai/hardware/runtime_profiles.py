"""Windows runtime profiles and the feature-flagged selection with automatic rollback.

``cuda128_compat`` is the stable default (repo-root requirements, torch 2.7.1+cu128).
``cuda132_blackwell`` is experimental: chosen only when the feature flag is on AND
every required probe passed in that runtime; otherwise selection rolls back to compat.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Tuple

FEATURE_FLAG_ENV = "SYNBAI_ENABLE_CUDA132"
REQUIRED_PROBES = ("device", "kernel_sm", "matmul_bf16", "matmul_fp16", "sdpa_bf16", "audio_save")


@dataclass(frozen=True)
class RuntimeProfile:
    """A Python runtime with a specific torch/CUDA build."""

    name: str
    torch_build: str
    requirements: str
    python: str
    experimental: bool


COMPAT = RuntimeProfile(
    name="cuda128_compat",
    torch_build="2.7.1+cu128",
    requirements="requirements.txt",
    python=r"python_embeded\python.exe",
    experimental=False,
)
BLACKWELL = RuntimeProfile(
    name="cuda132_blackwell",
    torch_build="2.15.0+cu132",
    requirements=r"synbai\runtime\requirements-cuda132-blackwell.txt",
    python=r".venv\cu132\Scripts\python.exe",
    experimental=True,
)
PROFILES: Dict[str, RuntimeProfile] = {p.name: p for p in (COMPAT, BLACKWELL)}


def flag_enabled(env: Optional[Mapping[str, str]] = None) -> bool:
    """True when the experimental CUDA 13.2 profile is explicitly enabled."""
    value = (env if env is not None else os.environ).get(FEATURE_FLAG_ENV, "")
    return value.strip().lower() in {"1", "true", "yes", "on"}


def failed_probes(probe_report: Optional[Dict[str, Any]]) -> List[str]:
    """Names of required probes that failed or are missing from ``probe_report``."""
    if not probe_report:
        return list(REQUIRED_PROBES)
    passed = {p["name"] for p in probe_report.get("probes", []) if p.get("ok")}
    return [name for name in REQUIRED_PROBES if name not in passed]


def select_runtime(enabled: bool, probe_report: Optional[Dict[str, Any]]) -> Tuple[RuntimeProfile, str]:
    """Return the profile to use and a human-readable reason (rollback is automatic)."""
    if not enabled:
        return COMPAT, f"{FEATURE_FLAG_ENV} is off; using stable profile"
    failed = failed_probes(probe_report)
    if failed:
        return COMPAT, f"rollback to {COMPAT.name}: probes failed or missing: {', '.join(failed)}"
    return BLACKWELL, "all required probes passed"
