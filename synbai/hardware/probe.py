"""Collect hardware and runtime facts for diagnostics.

Privacy rule: never collect hostnames, user names, GPU UUIDs, serial numbers,
PCI bus ids or any other stable hardware fingerprint.
"""

from __future__ import annotations

import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable, Dict, Optional

SCHEMA_VERSION = 1
_GIB = 1024 ** 3


def _gib(value: float) -> float:
    """Convert bytes to GiB rounded to two decimals."""
    return round(value / _GIB, 2)


def query_nvidia_driver(run: Callable[..., Any] = subprocess.run) -> Optional[str]:
    """Return the NVIDIA driver version reported by ``nvidia-smi``, or None if unavailable."""
    cmd = ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"]
    try:
        out = run(cmd, capture_output=True, text=True, timeout=10, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    lines = [line.strip() for line in str(out.stdout).splitlines() if line.strip()]
    return lines[0] if lines else None


def collect_gpu_info(torch_module: Any) -> Dict[str, Any]:
    """Describe CUDA device 0 through torch.

    Returns a dict with ``cuda_available`` False (and no GPU fields) when CUDA is absent.
    """
    version = getattr(torch_module, "version", None)
    info: Dict[str, Any] = {
        "cuda_available": False,
        "torch_cuda_runtime": getattr(version, "cuda", None),
    }
    try:
        available = bool(torch_module.cuda.is_available())
    except (RuntimeError, AttributeError):
        available = False
    if not available:
        return info
    props = torch_module.cuda.get_device_properties(0)
    free_bytes, total_bytes = torch_module.cuda.mem_get_info(0)
    arch_list = list(torch_module.cuda.get_arch_list())
    sm_tag = f"sm_{props.major}{props.minor}"
    info.update(
        cuda_available=True,
        gpu_name=str(props.name),
        compute_capability=f"{props.major}.{props.minor}",
        vram_total_gib=_gib(total_bytes),
        vram_free_gib=_gib(free_bytes),
        arch_list=arch_list,
        arch_supported=sm_tag in arch_list,
    )
    return info


def collect_memory_info(psutil_module: Any = None) -> Dict[str, Optional[float]]:
    """Return total and available system RAM in GiB (None values if psutil is missing)."""
    if psutil_module is None:
        try:
            import psutil as psutil_module  # type: ignore[no-redef]
        except ImportError:
            return {"ram_total_gib": None, "ram_available_gib": None}
    vm = psutil_module.virtual_memory()
    return {"ram_total_gib": _gib(vm.total), "ram_available_gib": _gib(vm.available)}


def collect_platform_info() -> Dict[str, str]:
    """Return OS and Python version facts, deliberately excluding ``platform.node()``."""
    return {
        "os": platform.system(),
        "os_release": platform.release(),
        "os_version": platform.version(),
        "machine": platform.machine(),
        "python_version": platform.python_version(),
    }


def select_profile(vram_total_gib: float) -> Dict[str, Any]:
    """Map VRAM to the existing ACE-Step tier and its recommended LM (no new logic)."""
    from acestep.gpu_config import GPU_TIER_CONFIGS, get_gpu_tier

    tier = get_gpu_tier(vram_total_gib)
    config = GPU_TIER_CONFIGS[tier]
    return {
        "acestep_tier": tier,
        "recommended_lm_model": config["recommended_lm_model"] or None,
        "offload_to_cpu_default": config["offload_to_cpu_default"],
        "quantization_default": config["quantization_default"],
    }


def collect_hardware_info(
    torch_module: Any = None,
    psutil_module: Any = None,
    run: Callable[..., Any] = subprocess.run,
    disk_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Assemble the full diagnostic record (all inputs injectable for tests)."""
    if torch_module is None:
        import torch as torch_module  # type: ignore[no-redef]
    gpu = collect_gpu_info(torch_module)
    target = disk_path or Path.cwd()
    return {
        "schema_version": SCHEMA_VERSION,
        "platform": collect_platform_info(),
        "python_executable_is_embedded": "python_embeded" in sys.executable,
        "torch_version": str(getattr(torch_module, "__version__", "unknown")),
        "nvidia_driver": query_nvidia_driver(run) if gpu["cuda_available"] else None,
        "gpu": gpu,
        "memory": collect_memory_info(psutil_module),
        "disk_free_gib": _gib(shutil.disk_usage(target).free),
        "profile": select_profile(gpu.get("vram_total_gib", 0.0)),
    }
