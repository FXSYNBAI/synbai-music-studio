"""Benchmark session: engine settings, handler initialization and the run loop."""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from synbai.benchmark.corpus import standard_cases, warmup_case
from synbai.benchmark.local_models import block_auto_download, missing_components
from synbai.benchmark.runner import run_case
from synbai.benchmark.schema import BenchmarkReport


class MissingModelsError(RuntimeError):
    """Raised when required checkpoints are absent; the benchmark never downloads them."""


@dataclass(frozen=True)
class EngineSettings:
    """Engine options passed unchanged to the ACE-Step facades."""

    dit_model: str = "acestep-v15-turbo"
    lm_model: Optional[str] = None
    lm_backend: str = "pt"
    device: str = "auto"
    offload_to_cpu: bool = False
    offload_dit_to_cpu: bool = False
    quantization: Optional[str] = None
    compile_model: bool = False
    use_flash_attention: bool = False


def init_handlers(project_root: Path, settings: EngineSettings) -> Tuple[Any, Any]:
    """Create and initialize DiT (+ optional LM) handlers from local checkpoints only.

    Raises:
        MissingModelsError: if a required component directory is missing.
        RuntimeError: if an ACE-Step facade reports an initialization failure.
    """
    checkpoints = project_root / "checkpoints"
    missing = missing_components(checkpoints, settings.dit_model, settings.lm_model)
    if missing:
        raise MissingModelsError(f"Missing local checkpoints: {missing}")

    from acestep.handler import AceStepHandler
    from acestep.llm_inference import LLMHandler

    dit, llm = AceStepHandler(), LLMHandler()
    with block_auto_download():
        status, ok = dit.initialize_service(
            project_root=str(project_root), config_path=settings.dit_model, device=settings.device,
            use_flash_attention=settings.use_flash_attention, compile_model=settings.compile_model,
            offload_to_cpu=settings.offload_to_cpu, offload_dit_to_cpu=settings.offload_dit_to_cpu,
            quantization=settings.quantization,
        )
    if not ok:
        raise RuntimeError(f"DiT init failed: {status}")
    if settings.lm_model:
        status, ok = llm.initialize(
            checkpoint_dir=str(checkpoints), lm_model_path=settings.lm_model, backend=settings.lm_backend,
            device=settings.device, offload_to_cpu=settings.offload_to_cpu, dtype=None,
        )
        if not ok:
            raise RuntimeError(f"LM init failed: {status}")
    return dit, llm


def run_benchmark(
    project_root: Path,
    settings: EngineSettings,
    hardware: Dict[str, Any],
    save_dir: str,
    durations: List[float],
    repeats: int = 1,
    init_fn: Callable[[Path, EngineSettings], Tuple[Any, Any]] = init_handlers,
    case_runner: Callable[..., Any] = run_case,
    cuda: Any = None,
    psutil_module: Any = None,
) -> BenchmarkReport:
    """Initialize once, run one warm-up, then each duration ``repeats`` times."""
    report = BenchmarkReport(
        created_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        hardware=hardware, settings=asdict(settings),
    )
    start = time.perf_counter()
    dit, llm = init_fn(project_root, settings)
    report.init_s = round(time.perf_counter() - start, 3)
    use_lm = settings.lm_model is not None
    extra = {"cuda": cuda, "psutil_module": psutil_module}
    report.runs.append(case_runner(dit, llm, warmup_case(use_lm), save_dir, warmup=True, **extra))
    for case in standard_cases(use_lm, durations):
        for _ in range(repeats):
            report.runs.append(case_runner(dit, llm, case, save_dir, **extra))
    return report
