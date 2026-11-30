"""Smoke tests: main imports, GPU profile selection, mocked downloads and CUDA-less fallback.

No model weights are loaded and no network access happens.
"""

import os
import tempfile
import unittest
from unittest import mock


class ImportSmokeTests(unittest.TestCase):
    """The ACE-Step facades Synbai depends on must import cleanly."""

    def test_core_modules_import(self):
        """Success path: engine facades and Synbai modules import without side effects."""
        import acestep.gpu_config  # noqa: F401
        import acestep.handler  # noqa: F401
        import acestep.inference  # noqa: F401
        import acestep.model_downloader  # noqa: F401
        import synbai.benchmark.session  # noqa: F401
        import synbai.hardware.probe  # noqa: F401


class ProfileSelectionTests(unittest.TestCase):
    """Existing ACE-Step tier logic as seen on the RTX 5050 (7.93 GiB)."""

    def test_rtx5050_reported_vram_maps_to_tier3_with_lm_06b(self):
        """The measured 7.93 GiB selects tier3, recommending LM 0.6B with offload + INT8."""
        from acestep.gpu_config import get_gpu_config

        cfg = get_gpu_config(7.93)
        self.assertEqual(cfg.tier, "tier3")
        self.assertEqual(cfg.recommended_lm_model, "acestep-5Hz-lm-0.6B")
        self.assertNotIn("acestep-5Hz-lm-1.7B", cfg.available_lm_models)

    def test_simulated_vram_env_override(self):
        """MAX_CUDA_VRAM simulation still works (non-target behaviour unchanged)."""
        from acestep import gpu_config

        with mock.patch.dict(os.environ, {"MAX_CUDA_VRAM": "12"}):
            self.assertAlmostEqual(gpu_config.get_gpu_memory_gb(), 12.0, places=1)


class DownloadMockTests(unittest.TestCase):
    """Download manager behaviour with the network layer mocked out."""

    def test_existing_model_skips_download(self):
        """ensure_lm_model does not download when the directory exists."""
        from acestep import model_downloader as md

        with mock.patch.object(md, "check_model_exists", return_value=True), \
                mock.patch.object(md, "_smart_download") as smart:
            ok, _msg = md.ensure_lm_model("acestep-5Hz-lm-0.6B")
        self.assertTrue(ok)
        smart.assert_not_called()

    def test_missing_model_routes_to_mocked_download(self):
        """A missing LM goes through _smart_download (mocked: no real network)."""
        from acestep import model_downloader as md

        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(md, "check_model_exists", return_value=False), \
                mock.patch.object(md, "_smart_download", return_value=(True, "mocked")) as smart:
            md.ensure_lm_model("acestep-5Hz-lm-0.6B", checkpoints_dir=tmp)
        smart.assert_called_once()


class NoCudaFallbackTests(unittest.TestCase):
    """Controlled behaviour on machines without CUDA."""

    def test_no_cuda_reports_zero_vram_and_cpu_tier(self):
        """With CUDA/MPS/XPU unavailable, VRAM is 0 and the lowest tier is used."""
        import torch

        from acestep import gpu_config

        with mock.patch.dict(os.environ, {}, clear=False), \
                mock.patch.object(torch.cuda, "is_available", return_value=False), \
                mock.patch.object(torch.backends.mps, "is_available", return_value=False):
            os.environ.pop("MAX_CUDA_VRAM", None)
            if hasattr(torch, "xpu"):
                with mock.patch.object(torch.xpu, "is_available", return_value=False):
                    vram = gpu_config.get_gpu_memory_gb()
            else:
                vram = gpu_config.get_gpu_memory_gb()
        self.assertEqual(vram, 0)
        self.assertEqual(gpu_config.get_gpu_tier(vram), "tier1")


if __name__ == "__main__":
    unittest.main()
