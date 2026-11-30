"""Unit tests for probe plumbing (no GPU: real probes are exercised by cuda_probe on hardware)."""

import unittest
from types import SimpleNamespace

from synbai.hardware import cuda_checks
from synbai.hardware.cuda_probe import probe_plan, run_all
from synbai.hardware.runtime_profiles import REQUIRED_PROBES


class RunProbeTests(unittest.TestCase):
    """run_probe must time and capture outcomes without raising."""

    def test_success_detail_returned(self):
        """Success path: detail string and ok flag are recorded."""
        result = cuda_checks.run_probe("x", lambda: "fine")
        self.assertTrue(result.ok)
        self.assertEqual(result.detail, "fine")
        self.assertGreaterEqual(result.seconds, 0.0)

    def test_exception_becomes_failed_result(self):
        """Edge case: probe exceptions are converted to ok=False with the error text."""

        def boom():
            raise RuntimeError("no kernel image is available")

        result = cuda_checks.run_probe("kernel_sm", boom)
        self.assertFalse(result.ok)
        self.assertIn("no kernel image", result.detail)

    def test_device_probe_fails_without_cuda(self):
        """A CUDA-less torch makes the device probe fail cleanly."""
        fake = SimpleNamespace(cuda=SimpleNamespace(is_available=lambda: False))
        self.assertFalse(cuda_checks.run_probe("device", lambda: cuda_checks.check_device(fake)).ok)

    def test_plan_covers_required_probes(self):
        """Every probe required by profile selection is part of the plan."""
        names = [name for name, _ in probe_plan()]
        self.assertTrue(set(REQUIRED_PROBES).issubset(names))

    def test_run_all_reports_failure_without_cuda(self):
        """Non-target: on a CUDA-less torch the report is produced and all_ok is False."""
        fake = SimpleNamespace(
            __version__="0", version=SimpleNamespace(cuda=None),
            cuda=SimpleNamespace(is_available=lambda: False),
        )
        rep = run_all(fake)
        self.assertFalse(rep["all_ok"])
        self.assertEqual(rep["probes"][0]["name"], "device")


if __name__ == "__main__":
    unittest.main()
