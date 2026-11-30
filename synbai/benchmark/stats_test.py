"""Tests for synbai.benchmark.stats."""

import unittest

from synbai.benchmark.schema import BenchmarkRun
from synbai.benchmark.stats import STABILITY_MIN_RUNS, aggregate_runs


def _run(case_id, wall_s, success=True, warmup=False, rtf_audio=None, vram=None):
    return BenchmarkRun(
        case_id=case_id,
        warmup=warmup,
        success=success,
        wall_s=wall_s,
        audio_duration_s=rtf_audio,
        peak_vram_allocated_gib=vram,
    )


class AggregateRunsTests(unittest.TestCase):

    def test_empty_returns_empty(self):
        self.assertEqual(aggregate_runs([]), {})

    def test_warmup_runs_excluded(self):
        runs = [_run("a", 5.0, warmup=True)]
        self.assertEqual(aggregate_runs(runs), {})

    def test_failed_runs_excluded(self):
        runs = [_run("a", 5.0, success=False)]
        self.assertEqual(aggregate_runs(runs), {})

    def test_single_run_stats(self):
        runs = [_run("a", 10.0)]
        stats = aggregate_runs(runs)
        self.assertIn("a", stats)
        s = stats["a"]
        self.assertEqual(s.n, 1)
        self.assertEqual(s.wall_mean, 10.0)
        self.assertEqual(s.wall_std, 0.0)
        self.assertEqual(s.wall_min, 10.0)
        self.assertEqual(s.wall_max, 10.0)

    def test_three_runs_mean_and_std(self):
        runs = [_run("a", 10.0), _run("a", 10.2), _run("a", 9.8)]
        stats = aggregate_runs(runs)["a"]
        self.assertEqual(stats.n, 3)
        self.assertAlmostEqual(stats.wall_mean, 10.0, places=2)
        self.assertGreater(stats.wall_std, 0.0)

    def test_stable_verdict_requires_three_runs_and_low_cv(self):
        # Identical wall times → cv == 0 → stable if n >= 3
        runs = [_run("a", 10.0), _run("a", 10.0), _run("a", 10.0)]
        stats = aggregate_runs(runs)["a"]
        self.assertTrue(stats.stable)

    def test_unstable_when_fewer_than_three_runs(self):
        runs = [_run("a", 10.0), _run("a", 10.0)]
        self.assertFalse(aggregate_runs(runs)["a"].stable)

    def test_unstable_when_high_variance(self):
        # CV will be high: 1, 10, 100 → std >> mean
        runs = [_run("a", 1.0), _run("a", 10.0), _run("a", 100.0)]
        self.assertFalse(aggregate_runs(runs)["a"].stable)

    def test_rtf_computed_when_audio_duration_present(self):
        runs = [_run("a", 30.0, rtf_audio=60.0)]
        stats = aggregate_runs(runs)["a"]
        # rtf = wall / audio = 0.5
        self.assertAlmostEqual(stats.rtf_mean, 0.5, places=3)

    def test_vram_aggregated(self):
        runs = [_run("a", 10.0, vram=4.0), _run("a", 10.0, vram=5.0), _run("a", 10.0, vram=4.5)]
        stats = aggregate_runs(runs)["a"]
        self.assertAlmostEqual(stats.vram_mean, 4.5, places=2)
        self.assertEqual(stats.vram_max, 5.0)

    def test_multiple_case_ids(self):
        runs = [_run("a", 5.0), _run("b", 10.0)]
        stats = aggregate_runs(runs)
        self.assertIn("a", stats)
        self.assertIn("b", stats)

    def test_wall_cv_property(self):
        runs = [_run("a", 10.0), _run("a", 10.0), _run("a", 10.0)]
        stats = aggregate_runs(runs)["a"]
        self.assertEqual(stats.wall_cv, 0.0)
