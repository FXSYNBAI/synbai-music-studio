"""Tests for synbai.benchmark.compare_cmd — load_report public API."""

import json
import tempfile
import unittest
from pathlib import Path


def _write_report(path: Path, runs) -> None:
    """Write a minimal BenchmarkReport JSON."""
    path.write_text(
        json.dumps({
            "created_utc": "2026-01-01T00:00:00Z",
            "hardware": {},
            "settings": {},
            "init_s": None,
            "schema_version": 1,
            "runs": runs,
        }),
        encoding="utf-8",
    )


class LoadReportTests(unittest.TestCase):
    """load_report is public and returns typed BenchmarkReport."""

    def test_load_report_returns_runs(self):
        """Success path: load_report parses runs from JSON file."""
        from synbai.benchmark.compare_cmd import load_report
        from synbai.benchmark.schema import BenchmarkRun

        run_data = [
            {"case_id": "std-30s-nolm", "warmup": False, "success": True, "wall_s": 5.0},
        ]
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "report.json"
            _write_report(p, run_data)
            report = load_report(p)

        self.assertEqual(len(report.runs), 1)
        self.assertIsInstance(report.runs[0], BenchmarkRun)
        self.assertEqual(report.runs[0].case_id, "std-30s-nolm")
        self.assertAlmostEqual(report.runs[0].wall_s, 5.0)

    def test_load_report_empty_runs(self):
        """Regression: JSON with empty runs list → report with no runs."""
        from synbai.benchmark.compare_cmd import load_report

        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "empty.json"
            _write_report(p, [])
            report = load_report(p)

        self.assertEqual(report.runs, [])

    def test_load_report_aggregate_runs_compatible(self):
        """report.runs can be passed directly to aggregate_runs."""
        from synbai.benchmark.compare_cmd import load_report
        from synbai.benchmark.stats import aggregate_runs

        runs_data = [
            {"case_id": "std-30s-nolm", "warmup": False, "success": True, "wall_s": w}
            for w in [5.0, 5.1, 4.9]
        ]
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "r.json"
            _write_report(p, runs_data)
            report = load_report(p)

        stats = aggregate_runs(report.runs)
        self.assertIn("std-30s-nolm", stats)
        self.assertTrue(stats["std-30s-nolm"].stable)


if __name__ == "__main__":
    unittest.main()
