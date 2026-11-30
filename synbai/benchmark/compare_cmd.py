"""CLI: compare two JSON benchmark reports and print a Markdown summary.

Usage:
    python -m synbai.benchmark.compare_cmd a.json b.json [--label-a A] [--label-b B] [--out out.md]

The reports must both be ``BenchmarkReport`` JSON files produced by
``python -m synbai.benchmark``.  Each should have ``--repeats 3`` (or more)
so that the gate condition (≥ 3 stable runs) can be met.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from synbai.benchmark.compare import compare_reports
from synbai.benchmark.report_md import render_comparison_md, render_stats_md
from synbai.benchmark.schema import BenchmarkReport, BenchmarkRun
from synbai.benchmark.stats import aggregate_runs


def load_report(path: Path) -> BenchmarkReport:
    """Load a BenchmarkReport JSON produced by the benchmark CLI.

    Args:
        path: Path to the JSON file written by ``python -m synbai.benchmark``.

    Returns:
        Parsed ``BenchmarkReport`` with typed ``BenchmarkRun`` entries.
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    runs = [
        BenchmarkRun(
            case_id=r["case_id"],
            warmup=r["warmup"],
            success=r["success"],
            wall_s=r["wall_s"],
            audio_duration_s=r.get("audio_duration_s"),
            peak_vram_allocated_gib=r.get("peak_vram_allocated_gib"),
            peak_vram_reserved_gib=r.get("peak_vram_reserved_gib"),
            peak_process_ram_gib=r.get("peak_process_ram_gib"),
            phases_s=r.get("phases_s") or {},
            error=r.get("error"),
        )
        for r in data.get("runs", [])
    ]
    return BenchmarkReport(
        created_utc=data.get("created_utc", "unknown"),
        hardware=data.get("hardware", {}),
        settings=data.get("settings", {}),
        init_s=data.get("init_s"),
        runs=runs,
        schema_version=data.get("schema_version", 1),
    )


def _parse(argv: Optional[List[str]]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Compare two Synbai benchmark reports and print Markdown.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("report_a", type=Path, help="First JSON report.")
    p.add_argument("report_b", type=Path, help="Second JSON report.")
    p.add_argument("--label-a", default="A", help="Display name for report A.")
    p.add_argument("--label-b", default="B", help="Display name for report B.")
    p.add_argument("--out", type=Path, default=None, help="Write Markdown here (default: stdout).")
    return p.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    """Entry point: load, compare, render."""
    args = _parse(argv)
    report_a = load_report(args.report_a)
    report_b = load_report(args.report_b)

    stats_a = aggregate_runs(report_a.runs)
    stats_b = aggregate_runs(report_b.runs)
    comparisons = compare_reports(report_a, report_b, label_a=args.label_a, label_b=args.label_b)

    md = "\n\n".join([
        f"# Synbai Benchmark Comparison: {args.label_a} vs {args.label_b}",
        render_stats_md(stats_a, label=args.label_a),
        render_stats_md(stats_b, label=args.label_b),
        render_comparison_md(
            comparisons,
            heading=f"{args.label_a} vs {args.label_b}",
        ),
    ]) + "\n"

    if args.out:
        args.out.write_text(md, encoding="utf-8")
        print(f"Comparison written to {args.out}")
    else:
        sys.stdout.write(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
