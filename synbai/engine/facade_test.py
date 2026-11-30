"""Unit tests for SynbaiEngine facade (mocked handlers, no GPU needed)."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Tuple
from unittest import mock

from synbai.benchmark.session import EngineSettings
from synbai.engine.facade import GenerateRequest, SynbaiEngine
from synbai.engine.guard import MissingModelsError


def _make_fake_dit() -> SimpleNamespace:
    """A fake DiT handler with a model attribute and generate_music stub."""
    return SimpleNamespace(
        model=True,
        generate_music=mock.MagicMock(return_value={
            "audios": [{"path": "/tmp/out.wav"}],
            "success": True,
            "error": None,
            "generation_info": "",
            "extra_outputs": {},
            "status_message": "ok",
        }),
    )


def _make_fake_llm(initialized: bool = True) -> SimpleNamespace:
    return SimpleNamespace(llm_initialized=initialized)


def _fake_factory(_root: Path, _settings: EngineSettings) -> Tuple[Any, Any]:
    return _make_fake_dit(), _make_fake_llm()


class SynbaiEngineTests(unittest.TestCase):
    """Engine facade: init, generate, cancel, readiness."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.settings = EngineSettings(dit_model="acestep-v15-turbo", lm_model="acestep-5Hz-lm-0.6B")

    def tearDown(self):
        self.tmp.cleanup()

    def _engine(self, factory=None):
        return SynbaiEngine(self.root, self.settings, handler_factory=factory or _fake_factory)

    def test_not_ready_before_init(self):
        """Engine is not ready before initialize()."""
        engine = self._engine()
        self.assertFalse(engine.is_ready)

    def test_init_with_missing_models_raises(self):
        """Missing models raise MissingModelsError."""
        engine = self._engine()
        with self.assertRaises(MissingModelsError):
            engine.initialize()

    def test_init_with_all_models_succeeds(self):
        """When verify_required is patched to return [], init succeeds."""
        engine = self._engine()
        with mock.patch("synbai.engine.facade.verify_required", return_value=[]):
            status = engine.initialize()
        self.assertTrue(engine.is_ready)
        self.assertIn("ready", status.lower())

    def test_generate_calls_handler(self):
        """Generate passes parameters to the DiT handler."""
        engine = self._engine()
        with mock.patch("synbai.engine.facade.verify_required", return_value=[]):
            engine.initialize()
        req = GenerateRequest(caption="test", lyrics="[Verse]\nHello", duration_s=30)
        result = engine.generate(req)
        self.assertTrue(result["success"])
        engine._dit.generate_music.assert_called_once()
        call_kw = engine._dit.generate_music.call_args
        self.assertEqual(call_kw.kwargs.get("captions") or call_kw[1].get("captions", call_kw[0][0] if call_kw[0] else None), "test")

    def test_generate_without_init_raises(self):
        """Generate before init raises RuntimeError."""
        engine = self._engine()
        with self.assertRaises(RuntimeError):
            engine.generate(GenerateRequest())

    def test_cancel_sets_flag(self):
        """Cancel sets the internal event."""
        engine = self._engine()
        engine.cancel()
        self.assertTrue(engine._cancel.is_set())


class GenerateRequestTests(unittest.TestCase):
    """GenerateRequest defaults."""

    def test_defaults(self):
        r = GenerateRequest()
        self.assertEqual(r.caption, "")
        self.assertEqual(r.duration_s, 60.0)
        self.assertEqual(r.seed, -1)
        self.assertEqual(r.audio_format, "wav")


if __name__ == "__main__":
    unittest.main()
