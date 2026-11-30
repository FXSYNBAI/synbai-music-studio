"""Compare two sets of benchmark stats for the same cases.

A comparison is **conclusive** when both configs have ``RunStats.stable == True``
(n ≥ 3 **and** CV ≤ 5 %) and the speedup ratio is outside the ±10 % tie band.
Having n ≥ 3 is necessary but not sufficient; high variance makes a comparison
inconclusive even with enough runs.  Within the tie band the verdict is "tie".

Usage:
    from synbai.benchmark.compare import compare_reports
    comparisons = compare_reports(report_a, report_b, label_a="offload-min", label_b="offload-full")
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

from synbai.benchmark.schema import BenchmarkReport, BenchmarkRun
from synbai.benchmark.stats import RunStats, aggregate_runs

#: Minimum speedup ratio for a non-tie verdict (10 % margin).
TIE_BAND = 0.10


@dataclass
class CaseComparison:
    """Speed comparison between config A and config B for one case.

    Args:
        case_id: Case identifier.
        label_a: Display name for config A.
        label_b: Display name for config B.
        a_mean: Mean wall_s for A.
        b_mean: Mean wall_s for B.
        speedup: a_mean / b_mean; > 1 means B is faster; None when b_mean is 0.
        winner: "A", "B", "tie", or "inconclusive".
        conclusive: True when both have ≥ 3 runs.
    """

    case_id: str
    label_a: str
    label_b: str
    a_mean: float
    b_mean: float
    speedup: Optional[float]
    winner: str
    conclusive: bool

    @property
    def summary(self) -> str:
        """Human-readable one-line outcome."""
        if not self.conclusive:
            return f"{self.case_id}: inconclusive (need ≥ {3} runs per config)"
        if self.winner == "tie":
            return f"{self.case_id}: tie (speedup {self.speedup:.3f})"
        faster = self.winner
        pct = abs((self.speedup or 1.0) - 1.0) * 100
        return f"{self.case_id}: {faster} faster by {pct:.1f}% (speedup {self.speedup:.3f})"


def _winner(speedup: Optional[float], label_a: str, label_b: str, conclusive: bool) -> str:
    """Derive the winner label from speedup ratio."""
    if not conclusive or speedup is None:
        return "inconclusive"
    if speedup > 1.0 + TIE_BAND:
        return label_b  # B faster (lower wall_s)
    if speedup < 1.0 - TIE_BAND:
        return label_a  # A faster
    return "tie"


def compare_stats(
    stats_a: Dict[str, RunStats],
    stats_b: Dict[str, RunStats],
    label_a: str = "A",
    label_b: str = "B",
) -> Dict[str, CaseComparison]:
    """Compare case-by-case stats between two stat dictionaries.

    Args:
        stats_a: Output of ``aggregate_runs`` for config A.
        stats_b: Output of ``aggregate_runs`` for config B.
        label_a: Display name for config A.
        label_b: Display name for config B.

    Returns:
        Mapping from case_id to ``CaseComparison`` for cases present in both.
    """
    result: Dict[str, CaseComparison] = {}
    for case_id in sorted(set(stats_a) & set(stats_b)):
        sa, sb = stats_a[case_id], stats_b[case_id]
        conclusive = sa.stable and sb.stable
        speedup = round(sa.wall_mean / sb.wall_mean, 4) if sb.wall_mean > 0 else None
        result[case_id] = CaseComparison(
            case_id=case_id,
            label_a=label_a,
            label_b=label_b,
            a_mean=sa.wall_mean,
            b_mean=sb.wall_mean,
            speedup=speedup,
            winner=_winner(speedup, label_a, label_b, conclusive),
            conclusive=conclusive,
        )
    return result


def compare_reports(
    report_a: BenchmarkReport,
    report_b: BenchmarkReport,
    label_a: str = "A",
    label_b: str = "B",
) -> Dict[str, CaseComparison]:
    """Convenience wrapper: aggregate both reports then compare.

    Args:
        report_a: First ``BenchmarkReport``.
        report_b: Second ``BenchmarkReport``.
        label_a: Display name for the first report.
        label_b: Display name for the second report.

    Returns:
        Mapping from case_id to ``CaseComparison`` for shared cases.
    """
    return compare_stats(aggregate_runs(report_a.runs), aggregate_runs(report_b.runs), label_a, label_b)


def merge_runs(reports: List[BenchmarkReport]) -> List[BenchmarkRun]:
    """Flatten runs from multiple reports for the same config (increases n for stability)."""
    merged: List[BenchmarkRun] = []
    for report in reports:
        merged.extend(report.runs)
    return merged
