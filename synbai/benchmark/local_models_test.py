"""Unit tests for local checkpoint checks and the auto-download guard."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from synbai.benchmark.local_models import block_auto_download, missing_components


def make_dirs(root: Path, names):
    """Create empty component directories under ``root``."""
    for name in names:
        (root / name).mkdir(parents=True)


class MissingComponentsTests(unittest.TestCase):
    """Detection of required checkpoint directories."""

    def test_all_present_without_lm(self):
        """Success path: turbo + shared components, no LM requested, nothing missing."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_dirs(root, ["vae", "Qwen3-Embedding-0.6B", "acestep-v15-turbo"])
            self.assertEqual(missing_components(root, "acestep-v15-turbo", None), [])

    def test_lm_1_7b_not_required(self):
        """Regression: absence of acestep-5Hz-lm-1.7B must not count as missing."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_dirs(root, ["vae", "Qwen3-Embedding-0.6B", "acestep-v15-turbo", "acestep-5Hz-lm-0.6B"])
            self.assertEqual(missing_components(root, "acestep-v15-turbo", "acestep-5Hz-lm-0.6B"), [])

    def test_reports_missing_lm_and_vae(self):
        """Edge case: missing directories are listed by name."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_dirs(root, ["Qwen3-Embedding-0.6B", "acestep-v15-turbo"])
            self.assertEqual(missing_components(root, "acestep-v15-turbo", "lm-x"), ["vae", "lm-x"])


class BlockAutoDownloadTests(unittest.TestCase):
    """The guard must refuse downloads and restore the original hooks."""

    def _fake_handler_module(self):
        """Module stand-in whose ensure_* would 'download' if ever called."""
        calls = []
        module = SimpleNamespace(
            ensure_main_model=lambda *a, **k: calls.append("main") or (True, "downloaded"),
            ensure_dit_model=lambda *a, **k: calls.append("dit") or (True, "downloaded"),
            check_main_model_exists=lambda *a, **k: False,
        )
        return module, calls

    def test_downloads_refused_inside_guard(self):
        """Inside the guard ensure_* return failure and never call the original."""
        module, calls = self._fake_handler_module()
        with block_auto_download(module):
            self.assertTrue(module.check_main_model_exists("x"))
            self.assertFalse(module.ensure_main_model("x")[0])
            self.assertFalse(module.ensure_dit_model("m", "x")[0])
        self.assertEqual(calls, [])

    def test_hooks_restored_even_on_error(self):
        """Non-target behaviour: originals are restored after the block, even on exceptions."""
        module, _ = self._fake_handler_module()
        original = module.ensure_main_model
        with self.assertRaises(KeyError):
            with block_auto_download(module):
                raise KeyError("boom")
        self.assertIs(module.ensure_main_model, original)
        self.assertFalse(module.check_main_model_exists())


if __name__ == "__main__":
    unittest.main()
