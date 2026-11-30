"""Unit tests for audio signal comparison."""

import math
import unittest

import numpy as np

from synbai.benchmark.audio_compare import compare_signals


class CompareSignalsTests(unittest.TestCase):
    """Metrics for identical, slightly different and degenerate signals."""

    def setUp(self):
        t = np.linspace(0, 1, 48000, endpoint=False)
        self.stereo = np.stack([np.sin(2 * np.pi * 440 * t), np.sin(2 * np.pi * 220 * t)], axis=1) * 0.5

    def test_identical_signals_are_bit_exact(self):
        """Success path: identical input gives infinite SNR and correlation 1."""
        res = compare_signals(self.stereo, self.stereo.copy())
        self.assertTrue(res["bit_exact"])
        self.assertTrue(math.isinf(res["snr_db"]))
        self.assertAlmostEqual(res["correlation"], 1.0, places=6)

    def test_small_noise_gives_finite_high_snr(self):
        """A tiny perturbation is not bit-exact but keeps a high SNR."""
        noisy = self.stereo + np.random.default_rng(0).normal(0, 1e-4, self.stereo.shape)
        res = compare_signals(self.stereo, noisy)
        self.assertFalse(res["bit_exact"])
        self.assertGreater(res["snr_db"], 60.0)

    def test_length_mismatch_truncates(self):
        """Edge case: different lengths are flagged and compared on the overlap."""
        res = compare_signals(self.stereo, self.stereo[:24000])
        self.assertFalse(res["same_length"])
        self.assertEqual(res["samples_compared"], 24000)

    def test_silence_has_no_correlation(self):
        """Edge case: silent reference yields None correlation instead of NaN."""
        silent = np.zeros((1000, 2))
        res = compare_signals(silent, silent + 0.1)
        self.assertIsNone(res["correlation"])
        self.assertIsNone(res["snr_db"])


if __name__ == "__main__":
    unittest.main()
