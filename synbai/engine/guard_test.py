"""Unit tests for the engine guard: auto-download blocking and catalog verification."""

import tempfile
import unittest
from pathlib import Path
from types import ModuleType
from unittest import mock

from synbai.engine.guard import (
    MissingModelsError,
    _DIR_TO_ID,
    guarded_init,
    required_dirs,
    verify_required,
)
from synbai.models.fakes import make_catalog, make_entry


class RequiredDirsTests(unittest.TestCase):
    """Required component directories for a generation run."""

    def test_without_lm(self):
        """No-LM run needs vae, text-encoder, and DiT."""
        dirs = required_dirs("acestep-v15-turbo", None)
        self.assertIn("vae", dirs)
        self.assertIn("Qwen3-Embedding-0.6B", dirs)
        self.assertIn("acestep-v15-turbo", dirs)
        self.assertNotIn("acestep-5Hz-lm-0.6B", dirs)

    def test_with_lm(self):
        """LM run adds the LM directory."""
        dirs = required_dirs("acestep-v15-turbo", "acestep-5Hz-lm-0.6B")
        self.assertIn("acestep-5Hz-lm-0.6B", dirs)


class VerifyRequiredTests(unittest.TestCase):
    """Catalog-based verification of required checkpoints."""

    def test_missing_directory_is_reported(self):
        """A directory not on disk appears in the missing list."""
        with tempfile.TemporaryDirectory() as tmp:
            missing = verify_required(
                Path(tmp), "acestep-v15-turbo", None,
                catalog=make_catalog(),
            )
            self.assertTrue(len(missing) > 0)

    def test_unknown_model_falls_back_to_directory_check(self):
        """A model not in the catalog is checked by directory presence only."""
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "custom-model").mkdir()
            missing = verify_required(
                Path(tmp), "custom-model", None,
                catalog=make_catalog(),
            )
            self.assertNotIn("custom-model", missing)


class GuardedInitTests(unittest.TestCase):
    """The context manager patches and restores download hooks."""

    def test_patches_and_restores(self):
        """Download hooks are replaced inside the context and restored after."""
        fake_module = ModuleType("fake_handler")
        originals = {}
        for name in ("ensure_main_model", "ensure_dit_model", "check_main_model_exists"):
            fn = lambda *a, **kw: None
            setattr(fake_module, name, fn)
            originals[name] = fn

        with guarded_init(fake_module):
            self.assertIsNot(fake_module.ensure_main_model, originals["ensure_main_model"])
            ok, msg = fake_module.ensure_main_model()
            self.assertFalse(ok)
            self.assertTrue(fake_module.check_main_model_exists())

        for name, orig in originals.items():
            self.assertIs(getattr(fake_module, name), orig)

    def test_restores_on_error(self):
        """Hooks are restored even if the guarded block raises."""
        fake_module = ModuleType("fake_handler")
        for name in ("ensure_main_model", "ensure_dit_model", "check_main_model_exists"):
            setattr(fake_module, name, lambda: None)
        saved = {n: getattr(fake_module, n) for n in ("ensure_main_model",)}

        with self.assertRaises(ValueError):
            with guarded_init(fake_module):
                raise ValueError("boom")

        self.assertIs(fake_module.ensure_main_model, saved["ensure_main_model"])


class MissingModelsErrorTests(unittest.TestCase):
    """The error carries the list of missing models."""

    def test_message_lists_missing(self):
        err = MissingModelsError(["vae", "lm-0.6b"])
        self.assertIn("vae", str(err))
        self.assertIn("lm-0.6b", str(err))
        self.assertEqual(err.missing, ["vae", "lm-0.6b"])


if __name__ == "__main__":
    unittest.main()
