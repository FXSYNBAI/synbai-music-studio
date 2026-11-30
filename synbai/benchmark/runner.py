"""Execute one benchmark case through ``acestep.inference.generate_music`` and measure it."""

from __future__ import annotations

import time
from typing import Any, Callable, Dict, Optional

from synbai.benchmark.schema import BenchmarkCase, BenchmarkRun

_GIB = 1024 ** 3


def build_request(case: BenchmarkCase) -> tuple:
    """Translate a case into ACE-Step ``(GenerationParams, GenerationConfig)`` with a fixed seed."""
    from acestep.inference import GenerationConfig, GenerationParams

    params = GenerationParams(
        caption=case.caption,
        lyrics=case.lyrics,
        vocal_language=case.vocal_language,
        bpm=case.bpm,
        keyscale=case.keyscale,
        duration=case.duration_s,
        inference_steps=case.inference_steps,
        seed=case.seed,
        thinking=case.use_lm,
        use_cot_metas=case.use_lm,
        use_cot_caption=case.use_lm,
        use_cot_language=case.use_lm,
    )
    config = GenerationConfig(batch_size=1, use_random_seed=False, seeds=[case.seed], audio_format="wav")
    return params, config


def numeric_phases(extra_outputs: Dict[str, Any]) -> Dict[str, float]:
    """Extract numeric per-phase timings from ``extra_outputs['time_costs']``."""
    costs = (extra_outputs or {}).get("time_costs") or {}
    return {key: round(float(val), 3) for key, val in costs.items() if isinstance(val, (int, float))}


def audio_duration_s(result: Any, info_fn: Optional[Callable[[str], Any]] = None) -> Optional[float]:
    """Return the duration of the first produced audio file, or None if unreadable."""
    audios = getattr(result, "audios", None) or []
    path = audios[0].get("path") if audios else None
    if not path:
        return None
    if info_fn is None:
        import soundfile

        info_fn = soundfile.info
    try:
        return round(float(info_fn(path).duration), 3)
    except (OSError, RuntimeError, ValueError):
        return None


def _peak_ram_gib(psutil_module: Any) -> Optional[float]:
    """Process peak working set (Windows) or current RSS, in GiB."""
    if psutil_module is None:
        return None
    mem = psutil_module.Process().memory_info()
    return round(getattr(mem, "peak_wset", mem.rss) / _GIB, 3)


def run_case(
    dit_handler: Any,
    llm_handler: Any,
    case: BenchmarkCase,
    save_dir: str,
    warmup: bool = False,
    generate_fn: Optional[Callable[..., Any]] = None,
    cuda: Any = None,
    psutil_module: Any = None,
    clock: Callable[[], float] = time.perf_counter,
) -> BenchmarkRun:
    """Run ``case`` once; never raises for generation failures (they are recorded)."""
    if generate_fn is None:
        from acestep.inference import generate_music as generate_fn  # type: ignore[no-redef]
    params, config = build_request(case)
    if cuda is not None:
        cuda.reset_peak_memory_stats()
    start = clock()
    try:
        result = generate_fn(dit_handler, llm_handler, params, config, save_dir=save_dir)
    except Exception as exc:  # noqa: BLE001 - benchmark records any engine failure (incl. OOM)
        return BenchmarkRun(case.case_id, warmup, False, round(clock() - start, 3), error=repr(exc))
    wall = round(clock() - start, 3)
    return BenchmarkRun(
        case_id=case.case_id,
        warmup=warmup,
        success=bool(getattr(result, "success", False)),
        wall_s=wall,
        audio_duration_s=audio_duration_s(result),
        peak_vram_allocated_gib=round(cuda.max_memory_allocated() / _GIB, 3) if cuda is not None else None,
        peak_vram_reserved_gib=round(cuda.max_memory_reserved() / _GIB, 3) if cuda is not None else None,
        peak_process_ram_gib=_peak_ram_gib(psutil_module),
        phases_s=numeric_phases(getattr(result, "extra_outputs", {})),
        error=getattr(result, "error", None),
    )
