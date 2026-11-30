"""Tests for synbai.benchmark.compare."""

import unittest

from synbai.benchmark.schema import BenchmarkRun
from synbai.benchmark.stats import aggregate_runs
from synbai.benchmark.compare import CaseComparison, TIE_BAND, compare_stats


def _make_runs(case_id, walls, warmup=False):
    return [
        BenchmarkRun(case_id=case_id, warmup=warmup, success=True, wall_s=w)
        for w in walls
    ]


class CompareStatsTests(unittest.TestCase):

    def _compare(self, walls_a, walls_b, label_a="A", label_b="B"):
        stats_a = aggregate_runs(_make_runs("c1", walls_a))
        stats_b = aggregate_runs(_make_runs("c1", walls_b))
        return compare_stats(stats_a, stats_b, label_a=label_a, label_b=label_b)

    def test_empty_stats_produces_no_comparisons(self):
        self.assertEqual(compare_stats({}, {}), {})

    def test_no_shared_cases_produces_no_comparisons(self):
        sa = aggregate_runs(_make_runs("a", [10.0, 10.0, 10.0]))
        sb = aggregate_runs(_make_runs("b", [10.0, 10.0, 10.0]))
        self.assertEqual(compare_stats(sa, sb), {})

    def test_b_faster_winner(self):
        # A: 20s, B: 10s → speedup = 2.0 → B wins
        comps = self._compare([20.0, 20.0, 20.0], [10.0, 10.0, 10.0])
        self.assertEqual(comps["c1"].winner, "B")
        self.assertAlmostEqual(comps["c1"].speedup, 2.0, places=2)

    def test_a_faster_winner(self):
        # A: 10s, B: 20s → speedup = 0.5 → A wins
        comps = self._compare([10.0, 10.0, 10.0], [20.0, 20.0, 20.0])
        self.assertEqual(comps["c1"].winner, "A")

    def test_tie_within_band(self):
        # A: 10s, B: 10.05s → speedup ≈ 0.995 → within ±10%
        comps = self._compare([10.0, 10.0, 10.0], [10.05, 10.05, 10.05])
        self.assertEqual(comps["c1"].winner, "tie")

    def test_inconclusive_when_fewer_than_three_runs(self):
        comps = self._compare([10.0, 10.0], [5.0, 5.0])
        self.assertFalse(comps["c1"].conclusive)
        self.assertEqual(comps["c1"].winner, "inconclusive")

    def test_labels_propagated(self):
        comps = self._compare([10.0, 10.0, 10.0], [5.0, 5.0, 5.0], label_a="offload-min", label_b="offload-full")
        self.assertEqual(comps["c1"].label_b, "offload-full")
        self.assertEqual(comps["c1"].winner, "offload-full")

    def test_summary_contains_speedup(self):
        comps = self._compare([20.0, 20.0, 20.0], [10.0, 10.0, 10.0])
        summary = comps["c1"].summary
        self.assertIn("faster", summary)

    def test_inconclusive_when_n3_but_high_cv(self):
        """Regression: n=3 but high CV (> 5%) must NOT be conclusive."""
        # Wall times 1, 10, 100 → CV >> 5%
        stats_a = aggregate_runs(_make_runs("c1", [1.0, 10.0, 100.0]))
        stats_b = aggregate_runs(_make_runs("c1", [5.0, 5.0, 5.0]))
        # a has n=3 but is unstable; b is stable
        self.assertFalse(stats_a["c1"].stable)
        self.assertTrue(stats_b["c1"].stable)
        comps = compare_stats(stats_a, stats_b)
        self.assertFalse(comps["c1"].conclusive)
        self.assertEqual(comps["c1"].winner, "inconclusive")
