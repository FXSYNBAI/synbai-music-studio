"""Aggregate benchmark runs: compute mean/std/min/max/cv per case_id.

Usage:
    from synbai.benchmark.stats import aggregate_runs
    stats = aggregate_runs(report.runs)   # {case_id: RunStats}
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Optional

from synbai.benchmark.schema import BenchmarkRun

#: Coefficient of variation threshold for a "stable" case (5 %).
STABILITY_CV_THRESHOLD = 0.05
#: Minimum number of successful runs required for a stable verdict.
STABILITY_MIN_RUNS = 3


@dataclass
class RunStats:
    """Summary statistics for all successful, non-warmup runs of one case.

    Args:
        case_id: Identifier matching ``BenchmarkCase.case_id``.
        n: Number of runs included.
        wall_mean: Mean wall-clock time in seconds.
        wall_std: Sample standard deviation of wall_s.
        wall_min: Minimum wall_s.
        wall_max: Maximum wall_s.
        rtf_mean: Mean real-time factor (wall / audio_duration), or None.
        rtf_std: Std of RTF (None if fewer than 2 RTF samples).
        vram_mean: Mean peak VRAM allocated (GiB), or None.
        vram_max: Maximum peak VRAM allocated (GiB), or None.
    """

    case_id: str
    n: int
    wall_mean: float
    wall_std: float
    wall_min: float
    wall_max: float
    rtf_mean: Optional[float]
    rtf_std: Optional[float]
    vram_mean: Optional[float]
    vram_max: Optional[float]

    @property
    def wall_cv(self) -> float:
        """Coefficient of variation (std / mean); 0 when mean is zero."""
        return round(self.wall_std / self.wall_mean, 4) if self.wall_mean > 0 else 0.0

    @property
    def stable(self) -> bool:
        """True when n >= 3 and CV <= STABILITY_CV_THRESHOLD (5 %)."""
        return self.n >= STABILITY_MIN_RUNS and self.wall_cv <= STABILITY_CV_THRESHOLD


def _mean(values: List[float]) -> float:
    """Return the arithmetic mean of a non-empty list."""
    return sum(values) / len(values)


def _sample_std(values: List[float], mean: float) -> float:
    """Return the sample standard deviation (n-1 denominator)."""
    if len(values) < 2:
        return 0.0
    return math.sqrt(sum((v - mean) ** 2 for v in values) / (len(values) - 1))


def aggregate_runs(runs: List[BenchmarkRun]) -> Dict[str, RunStats]:
    """Group successful, non-warmup runs by case_id and compute stats.

    Args:
        runs: Flat list of ``BenchmarkRun`` objects from one or more sessions.

    Returns:
        Mapping from case_id to ``RunStats``; cases with zero valid runs are omitted.
    """
    groups: Dict[str, List[BenchmarkRun]] = {}
    for run in runs:
        if not run.warmup and run.success:
            groups.setdefault(run.case_id, []).append(run)

    result: Dict[str, RunStats] = {}
    for case_id, group in sorted(groups.items()):
        walls = [r.wall_s for r in group]
        rtfs = [r.rtf for r in group if r.rtf is not None]
        vrams = [r.peak_vram_allocated_gib for r in group if r.peak_vram_allocated_gib is not None]

        wm = _mean(walls)
        rtf_m = _mean(rtfs) if rtfs else None
        result[case_id] = RunStats(
            case_id=case_id,
            n=len(group),
            wall_mean=round(wm, 3),
            wall_std=round(_sample_std(walls, wm), 3),
            wall_min=round(min(walls), 3),
            wall_max=round(max(walls), 3),
            rtf_mean=round(rtf_m, 4) if rtf_m is not None else None,
            rtf_std=round(_sample_std(rtfs, rtf_m), 4) if rtf_m is not None and len(rtfs) >= 2 else None,
            vram_mean=round(_mean(vrams), 3) if vrams else None,
            vram_max=round(max(vrams), 3) if vrams else None,
        )
    return result
