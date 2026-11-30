"""Unit tests for the isolated 8 GB Blackwell hardware profile."""

import unittest

from synbai.hardware import rtx5050_profile as prof


def hw(cc="12.0", vram=7.93, cuda=True):
    """Minimal hardware record as produced by synbai.hardware.probe."""
    return {"gpu": {"cuda_available": cuda, "compute_capability": cc, "vram_total_gib": vram}}


class MatchesTests(unittest.TestCase):
    """Profile detection boundaries."""

    def test_rtx5050_matches(self):
        """Success path: the measured RTX 5050 record matches."""
        self.assertTrue(prof.matches(hw()))

    def test_other_gpus_do_not_match(self):
        """Edge cases: Ada (8.9), 16 GB Blackwell, or no CUDA do not match."""
        self.assertFalse(prof.matches(hw(cc="8.9")))
        self.assertFalse(prof.matches(hw(vram=15.9)))
        self.assertFalse(prof.matches(hw(cuda=False)))
        self.assertFalse(prof.matches({}))


class EngineSettingsTests(unittest.TestCase):
    """Settings must reflect the measured configuration."""

    def test_no_lm_keeps_dit_on_gpu(self):
        """Without LM: minimal offload (DiT on GPU); no compile/quantization."""
        s = prof.engine_settings(use_lm=False)
        self.assertTrue(s.offload_to_cpu)
        self.assertFalse(s.offload_dit_to_cpu)
        self.assertIsNone(s.quantization)
        self.assertFalse(s.compile_model)

    def test_lm_mode_uses_06b_with_same_offload(self):
        """With LM: 0.6B via pt backend, same minimal offload as no-LM mode."""
        s = prof.engine_settings(use_lm=True)
        self.assertFalse(s.offload_dit_to_cpu)
        self.assertEqual((s.lm_model, s.lm_backend), ("acestep-5Hz-lm-0.6B", "pt"))

    def test_never_selects_large_lm(self):
        """Regression: 1.7B/4B LM are never chosen for 8 GB."""
        self.assertIsNone(prof.engine_settings(use_lm=False).lm_model)
        self.assertNotIn("1.7B", prof.engine_settings(use_lm=True).lm_model)


if __name__ == "__main__":
    unittest.main()
