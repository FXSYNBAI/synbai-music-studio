"""Unit tests for synbai.hardware.probe (fake torch/psutil, no GPU or subprocess needed)."""

import subprocess
import sys
import unittest
from types import SimpleNamespace
from unittest import mock

from synbai.hardware import probe

_GIB = 1024 ** 3


def fake_torch(available: bool = True, total_gib: float = 7.93, free_gib: float = 6.9):
    """Build a minimal torch stand-in exposing the APIs probe.py uses."""
    props = SimpleNamespace(name="NVIDIA GeForce RTX 5050 Laptop GPU", major=12, minor=0)
    cuda = SimpleNamespace(
        is_available=lambda: available,
        get_device_properties=lambda _i: props,
        mem_get_info=lambda _i: (int(free_gib * _GIB), int(total_gib * _GIB)),
        get_arch_list=lambda: ["sm_86", "sm_90", "sm_120"],
    )
    return SimpleNamespace(cuda=cuda, version=SimpleNamespace(cuda="12.8"), __version__="2.7.1+cu128")


def fake_psutil():
    """psutil stand-in with 32 GiB total / 14 GiB available."""
    return SimpleNamespace(virtual_memory=lambda: SimpleNamespace(total=32 * _GIB, available=14 * _GIB))


def ok_run(*_a, **_k):
    """subprocess.run stand-in returning a driver version."""
    return SimpleNamespace(stdout="621.14\n")


def failing_run(*_a, **_k):
    """subprocess.run stand-in emulating a missing nvidia-smi."""
    raise FileNotFoundError("nvidia-smi")


class CollectHardwareInfoTests(unittest.TestCase):
    """Behaviour of the assembled diagnostic record."""

    def test_cuda_gpu_success_path(self):
        """A CUDA GPU yields VRAM, compute capability, arch support and the tier3 profile."""
        info = probe.collect_hardware_info(fake_torch(), fake_psutil(), run=ok_run)
        self.assertTrue(info["gpu"]["cuda_available"])
        self.assertEqual(info["gpu"]["compute_capability"], "12.0")
        self.assertTrue(info["gpu"]["arch_supported"])
        self.assertAlmostEqual(info["gpu"]["vram_total_gib"], 7.93, places=2)
        self.assertEqual(info["nvidia_driver"], "621.14")
        self.assertEqual(info["profile"]["acestep_tier"], "tier3")
        self.assertEqual(info["profile"]["recommended_lm_model"], "acestep-5Hz-lm-0.6B")
        self.assertEqual(info["memory"]["ram_total_gib"], 32.0)

    def test_no_cuda_falls_back_cleanly(self):
        """Without CUDA there are no GPU fields, no driver query and the CPU tier is chosen."""
        info = probe.collect_hardware_info(fake_torch(available=False), fake_psutil(), run=failing_run)
        self.assertFalse(info["gpu"]["cuda_available"])
        self.assertNotIn("vram_total_gib", info["gpu"])
        self.assertIsNone(info["nvidia_driver"])
        self.assertEqual(info["profile"]["acestep_tier"], "tier1")

    def test_missing_nvidia_smi_returns_none(self):
        """Edge case: nvidia-smi absent or failing does not raise."""
        self.assertIsNone(probe.query_nvidia_driver(failing_run))

        def timeout_run(*_a, **_k):
            raise subprocess.TimeoutExpired("nvidia-smi", 10)

        self.assertIsNone(probe.query_nvidia_driver(timeout_run))

    def test_missing_psutil_values_are_none(self):
        """Edge case: memory facts degrade to None when psutil cannot be imported."""
        with mock.patch.dict(sys.modules, {"psutil": None}):
            self.assertEqual(
                probe.collect_memory_info(), {"ram_total_gib": None, "ram_available_gib": None}
            )
        self.assertEqual(probe.collect_memory_info(fake_psutil())["ram_available_gib"], 14.0)

    def test_record_contains_no_personal_identifiers(self):
        """Privacy: hostname, user and stable hardware identifiers are never collected."""
        text = repr(probe.collect_hardware_info(fake_torch(), fake_psutil(), run=ok_run)).lower()
        for forbidden in ("hostname", "node", "user", "uuid", "serial", "bus_id"):
            self.assertNotIn(forbidden, text)

    def test_existing_tier_boundary_unchanged(self):
        """Non-target: 8.5 GiB still maps to the existing tier4 (no new tier logic)."""
        self.assertEqual(probe.select_profile(8.5)["acestep_tier"], "tier4")


if __name__ == "__main__":
    unittest.main()
