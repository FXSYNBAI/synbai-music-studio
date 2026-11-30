"""Unit tests for benchmark schema and the fixed corpus."""

import json
import unittest

from synbai.benchmark.corpus import STANDARD_SEED, standard_cases, warmup_case
from synbai.benchmark.schema import BenchmarkCase, BenchmarkReport, BenchmarkRun, real_time_factor


class SchemaTests(unittest.TestCase):
    """Validation, derived metrics and serialization."""

    def test_report_serializes_with_rtf(self):
        """Success path: a report with one run is JSON-serializable and includes RTF."""
        run = BenchmarkRun("std-30s-nolm", False, True, wall_s=15.0, audio_duration_s=30.0)
        report = BenchmarkReport("2026-11-30T00:00:00Z", {"gpu": {}}, {"dit_model": "x"}, init_s=1.0, runs=[run])
        data = json.loads(json.dumps(report.to_dict()))
        self.assertEqual(data["runs"][0]["rtf"], 0.5)
        self.assertEqual(data["schema_version"], 1)

    def test_rtf_none_for_failed_or_missing_audio(self):
        """Edge cases: failed runs and zero/unknown audio length have no RTF."""
        self.assertIsNone(BenchmarkRun("c", False, False, wall_s=3.0, audio_duration_s=30.0).rtf)
        self.assertIsNone(real_time_factor(3.0, None))
        self.assertIsNone(real_time_factor(3.0, 0.0))

    def test_invalid_case_rejected(self):
        """Regression guard: out-of-range duration or non-positive steps raise ValueError."""
        with self.assertRaises(ValueError):
            BenchmarkCase("c", duration_s=5.0, seed=1, caption="x", lyrics="y")
        with self.assertRaises(ValueError):
            BenchmarkCase("c", duration_s=30.0, seed=1, caption="x", lyrics="y", inference_steps=0)


class CorpusTests(unittest.TestCase):
    """The corpus must be identical across runs and configurations."""

    def test_standard_cases_are_deterministic(self):
        """Same inputs produce equal cases with the fixed seed and 30/60/120 s durations."""
        self.assertEqual(standard_cases(False), standard_cases(False))
        cases = standard_cases(True)
        self.assertEqual([c.duration_s for c in cases], [30.0, 60.0, 120.0])
        self.assertTrue(all(c.seed == STANDARD_SEED and c.use_lm for c in cases))

    def test_lm_and_nolm_share_prompt(self):
        """Only the LM flag and id differ between modes; prompt and lyrics stay identical."""
        a, b = standard_cases(False)[0], standard_cases(True)[0]
        self.assertEqual((a.caption, a.lyrics, a.seed), (b.caption, b.lyrics, b.seed))
        self.assertNotEqual(a.case_id, b.case_id)

    def test_warmup_is_short(self):
        """Warm-up uses the minimum duration so it costs little."""
        self.assertEqual(warmup_case(False).duration_s, 10.0)


if __name__ == "__main__":
    unittest.main()
