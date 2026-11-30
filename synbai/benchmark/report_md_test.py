"""Tests for synbai.benchmark.report_md."""

import unittest

from synbai.benchmark.schema import BenchmarkRun
from synbai.benchmark.stats import aggregate_runs
from synbai.benchmark.compare import compare_stats
from synbai.benchmark.report_md import (
    render_comparison_md,
    render_comparison_table,
    render_stats_md,
    render_stats_table,
)


def _runs(case_id, walls):
    return [BenchmarkRun(case_id=case_id, warmup=False, success=True, wall_s=w) for w in walls]


class StatsTableTests(unittest.TestCase):

    def test_renders_header_and_row(self):
        stats = aggregate_runs(_runs("std-30s-nolm", [5.0, 5.1, 4.9]))
        table = render_stats_table(stats)
        self.assertIn("std-30s-nolm", table)
        self.assertIn("mean", table)

    def test_stable_case_shows_checkmark(self):
        stats = aggregate_runs(_runs("a", [10.0, 10.0, 10.0]))
        self.assertIn("✅", render_stats_table(stats))

    def test_unstable_case_shows_warning(self):
        stats = aggregate_runs(_runs("a", [10.0, 10.1]))  # n < 3
        self.assertIn("⚠️", render_stats_table(stats))


class StatsMdTests(unittest.TestCase):

    def test_gate_met_message(self):
        stats = aggregate_runs(_runs("a", [10.0, 10.0, 10.0]))
        md = render_stats_md(stats, label="Test config")
        self.assertIn("Gate met", md)

    def test_gate_not_met_message(self):
        stats = aggregate_runs(_runs("a", [10.0]))
        md = render_stats_md(stats)
        self.assertIn("Gate NOT met", md)

    def test_empty_stats_reports_gate_not_met(self):
        """render_stats_md({}) must NEVER report Gate met; no valid cases is a failure."""
        md = render_stats_md({})
        self.assertNotIn("Gate met", md)
        self.assertIn("Gate NOT met", md)
        self.assertIn("no valid cases", md)


class ComparisonMdTests(unittest.TestCase):

    def _comps(self):
        stats_a = aggregate_runs(_runs("c1", [20.0, 20.0, 20.0]))
        stats_b = aggregate_runs(_runs("c1", [10.0, 10.0, 10.0]))
        return compare_stats(stats_a, stats_b, label_a="A", label_b="B")

    def test_comparison_table_contains_case_id(self):
        self.assertIn("c1", render_comparison_table(self._comps()))

    def test_comparison_md_contains_winner(self):
        md = render_comparison_md(self._comps())
        self.assertIn("B", md)
        self.assertIn("faster", md)

    def test_empty_comparison_fallback(self):
        md = render_comparison_md({})
        self.assertIn("No shared", md)

    def test_inconclusive_note_included(self):
        stats_a = aggregate_runs(_runs("c1", [10.0, 10.0]))  # n=2, inconclusive
        stats_b = aggregate_runs(_runs("c1", [5.0, 5.0]))
        comps = compare_stats(stats_a, stats_b)
        md = render_comparison_md(comps)
        self.assertIn("inconclusive", md)
