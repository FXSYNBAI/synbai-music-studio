"""Render benchmark stats and comparisons to Markdown.

Usage:
    from synbai.benchmark.report_md import render_stats_md, render_comparison_md
    print(render_stats_md(stats, label="offload-min"))
    print(render_comparison_md(comparisons))
"""

from __future__ import annotations

from typing import Dict, List

from synbai.benchmark.compare import CaseComparison
from synbai.benchmark.stats import RunStats


def _vram(val: float | None) -> str:
    return f"{val:.2f}" if val is not None else "—"


def _rtf(val: float | None) -> str:
    return f"{val:.3f}" if val is not None else "—"


def render_stats_table(stats: Dict[str, RunStats]) -> str:
    """Render a Markdown table with one row per case.

    Columns: case_id, n, mean (s), std, min, max, RTF, stable.
    """
    rows = [
        "| Case | n | mean (s) | std | min | max | RTF | stable |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for s in sorted(stats.values(), key=lambda x: x.case_id):
        stable = "✅" if s.stable else "⚠️"
        rows.append(
            f"| `{s.case_id}` | {s.n} | {s.wall_mean:.2f} | {s.wall_std:.2f} "
            f"| {s.wall_min:.2f} | {s.wall_max:.2f} | {_rtf(s.rtf_mean)} | {stable} |"
        )
    return "\n".join(rows)


def render_stats_md(stats: Dict[str, RunStats], label: str = "Config") -> str:
    """Full Markdown section for one config's stats, with gate verdict.

    Args:
        stats: Output of ``aggregate_runs``.
        label: Section heading.

    Returns:
        Markdown string.
    """
    unstable = [s for s in stats.values() if not s.stable]
    if not stats:
        gate = "**Gate NOT met**: no valid cases to evaluate."
    elif unstable:
        gate = (
            f"**Gate NOT met**: {len(unstable)} case(s) need more runs: "
            + ", ".join(f"`{s.case_id}` (n={s.n}, CV={s.wall_cv:.3f})" for s in unstable)
        )
    else:
        gate = "**Gate met**: all cases ≥ 3 stable runs (CV ≤ 5%)."
    return "\n".join([
        f"## {label}",
        "",
        render_stats_table(stats),
        "",
        gate,
    ])


def render_comparison_table(comparisons: Dict[str, CaseComparison]) -> str:
    """Render a Markdown comparison table (A vs B).

    Columns: case, A mean (s), B mean (s), speedup A/B, winner.
    """
    if not comparisons:
        return "_No shared cases to compare._"

    first = next(iter(comparisons.values()))
    la, lb = first.label_a, first.label_b
    rows = [
        f"| Case | {la} mean (s) | {lb} mean (s) | speedup A/B | winner |",
        "|---|---|---|---|---|",
    ]
    for case_id in sorted(comparisons):
        c = comparisons[case_id]
        spd = f"{c.speedup:.3f}" if c.speedup is not None else "—"
        rows.append(f"| `{c.case_id}` | {c.a_mean:.2f} | {c.b_mean:.2f} | {spd} | **{c.winner}** |")
    return "\n".join(rows)


def render_comparison_md(
    comparisons: Dict[str, CaseComparison],
    heading: str = "Config A vs Config B",
) -> str:
    """Full Markdown section for a comparison, with per-case summaries.

    Args:
        comparisons: Output of ``compare_reports`` or ``compare_stats``.
        heading: Section heading.

    Returns:
        Markdown string.
    """
    summaries = [f"- {c.summary}" for c in sorted(comparisons.values(), key=lambda x: x.case_id)]
    sections: List[str] = [
        f"## {heading}",
        "",
        render_comparison_table(comparisons),
        "",
        "### Verdicts",
        "\n".join(summaries) if summaries else "_No comparisons._",
    ]
    inconclusive = [c for c in comparisons.values() if not c.conclusive]
    if inconclusive:
        sections += [
            "",
            f"> ⚠️ {len(inconclusive)} case(s) inconclusive — run with `--repeats 3` per config.",
        ]
    return "\n".join(sections)
