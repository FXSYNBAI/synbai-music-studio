"""Isolated hardware profile for ~8 GB Blackwell laptop GPUs (target: RTX 5050 Laptop).

Does not change ``acestep.gpu_config`` tiers; it only supplies explicit engine settings,
chosen from measured benchmarks (docs/synbai/CUDA_PROFILES.md).
"""

from __future__ import annotations

from typing import Any, Dict

from synbai.benchmark.session import EngineSettings

PROFILE_NAME = "blackwell_8gb"
MIN_VRAM_GIB = 7.0
MAX_VRAM_GIB = 8.5
LM_MODEL = "acestep-5Hz-lm-0.6B"


def matches(hardware: Dict[str, Any]) -> bool:
    """True for a CUDA GPU with compute capability 12.x and 7.0–8.5 GiB VRAM."""
    gpu = hardware.get("gpu") or {}
    if not gpu.get("cuda_available"):
        return False
    major = str(gpu.get("compute_capability", "0.0")).split(".")[0]
    vram = float(gpu.get("vram_total_gib") or 0.0)
    return major == "12" and MIN_VRAM_GIB <= vram <= MAX_VRAM_GIB


def engine_settings(use_lm: bool) -> EngineSettings:
    """Minimal offload, BF16 eager: DiT stays on GPU; VAE, text encoder and LM offload.

    Measured output is bit-exact with full offload and faster in 5 of 6 cases (the
    120 s LM case was slower in a single run; to be re-measured in Etapa 6). INT8 is
    excluded: it needs torch.compile and its quality is not yet validated.
    """
    return EngineSettings(
        dit_model="acestep-v15-turbo",
        lm_model=LM_MODEL if use_lm else None,
        lm_backend="pt",
        offload_to_cpu=True,
        offload_dit_to_cpu=False,
        quantization=None,
        compile_model=False,
        use_flash_attention=False,
    )
