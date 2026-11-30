"""Unit tests for Synbai app/UI logic (no Gradio import, no GPU needed)."""

import unittest
from unittest import mock


def _make_ok_engine(progress_aware=False):
    """Return a fake engine whose generate returns success."""
    fake_engine = mock.MagicMock()
    fake_engine.is_ready = False  # will be initialized on first call
    fake_engine.initialize.return_value = "ok"
    fake_engine.generate.return_value = {
        "success": True,
        "audios": [{"path": "/tmp/out.wav"}],
        "error": None,
    }
    return fake_engine


class OnGenerateInputValidationTests(unittest.TestCase):
    """Input validation in on_generate (mocked engine)."""

    def _call(self, **kwargs):
        """Import and call on_generate with defaults overridden by kwargs."""
        from synbai.ui.generate_tab import on_generate
        defaults = dict(
            caption="lo-fi hip hop",
            lyrics_text="[Verse]\nHello world",
            instrumental=False,
            language="unknown",
            bpm_text="",
            keyscale="",
            preset_key="quick",
            seed=-1,
            engine_state=None,
            build_engine_fn=mock.MagicMock(),
        )
        defaults.update(kwargs)
        return on_generate(**defaults)

    def test_caption_too_long_returns_error(self):
        """Caption over 512 chars is rejected before engine runs."""
        audio, status, _ = self._call(caption="x" * 600)
        self.assertIsNone(audio)
        self.assertIn("exceed", status)

    def test_invalid_bpm_returns_error(self):
        """Non-numeric BPM is caught before engine runs."""
        audio, status, _ = self._call(bpm_text="fast")
        self.assertIsNone(audio)
        self.assertIn("BPM", status)

    def test_instrumental_bypasses_lyrics_validation(self):
        """Instrumental mode skips lyrics validation; engine is called."""
        fake_engine = mock.MagicMock()
        fake_engine.is_ready = True
        fake_engine.generate.return_value = {
            "success": True,
            "audios": [{"path": "/tmp/out.wav"}],
            "error": None,
        }
        fake_build = mock.MagicMock(return_value=fake_engine)
        fake_engine.initialize.return_value = "ok"
        with mock.patch("synbai.engine.facade.verify_required", return_value=[]):
            audio, status, _ = self._call(
                instrumental=True,
                lyrics_text="bad lyrics" * 1000,
                build_engine_fn=fake_build,
            )
        self.assertIsNotNone(audio)

    def test_missing_models_returns_error(self):
        """MissingModelsError is caught and returned as a status."""
        from synbai.engine.guard import MissingModelsError as MME
        fake_engine = mock.MagicMock()
        fake_engine.is_ready = False
        fake_engine.initialize.side_effect = MME(["vae"])
        fake_build = mock.MagicMock(return_value=fake_engine)
        audio, status, _ = self._call(build_engine_fn=fake_build)
        self.assertIsNone(audio)
        self.assertIn("missing", status.lower())


class ModelStatusTextTests(unittest.TestCase):
    """_model_status_text returns a string even when models are absent."""

    def test_returns_string(self):
        from synbai.app import _model_status_text
        result = _model_status_text()
        self.assertIsInstance(result, str)
        self.assertTrue(result)


class GradioProgressTests(unittest.TestCase):
    """on_generate calls the progress callback at the right phases."""

    def _call_with_progress(self, **kwargs):
        from synbai.ui.generate_tab import on_generate
        from synbai.engine.guard import MissingModelsError as MME
        progress = mock.MagicMock()
        defaults = dict(
            caption="lo-fi hip hop",
            lyrics_text="[Verse]\nHello world",
            instrumental=False,
            language="unknown",
            bpm_text="",
            keyscale="",
            preset_key="quick",
            seed=-1,
            engine_state=None,
            build_engine_fn=mock.MagicMock(return_value=_make_ok_engine()),
            progress=progress,
        )
        defaults.update(kwargs)
        result = on_generate(**defaults)
        return result, progress

    def test_progress_called_at_init_phase(self):
        """Progress callback is called with fraction ~0.05 when initializing engine."""
        with mock.patch("synbai.engine.facade.verify_required", return_value=[]):
            (audio, status, _), prog = self._call_with_progress()
        fractions = [call.args[0] for call in prog.call_args_list if call.args]
        self.assertTrue(any(f <= 0.10 for f in fractions), f"expected init-phase progress, got {fractions}")

    def test_progress_called_at_generate_phase(self):
        """Progress callback is called with fraction ~0.15 at start of generation."""
        with mock.patch("synbai.engine.facade.verify_required", return_value=[]):
            (audio, status, _), prog = self._call_with_progress()
        fractions = [call.args[0] for call in prog.call_args_list if call.args]
        self.assertTrue(any(0.10 < f <= 0.50 for f in fractions), f"expected generate-phase progress, got {fractions}")

    def test_progress_called_at_1_0_on_success(self):
        """Progress callback is called with exactly 1.0 when generation succeeds."""
        with mock.patch("synbai.engine.facade.verify_required", return_value=[]):
            (audio, status, _), prog = self._call_with_progress()
        fractions = [call.args[0] for call in prog.call_args_list if call.args]
        self.assertIn(1.0, fractions, f"expected progress(1.0) on success, got {fractions}")
        self.assertIsNotNone(audio)

    def test_progress_not_called_on_input_error(self):
        """Progress is NOT called when input validation rejects before engine runs."""
        _, prog = self._call_with_progress(caption="x" * 600)
        prog.assert_not_called()

    def test_no_crash_when_progress_is_none(self):
        """on_generate does not crash when progress=None (no Gradio context)."""
        from synbai.ui.generate_tab import on_generate
        with mock.patch("synbai.engine.facade.verify_required", return_value=[]):
            engine = _make_ok_engine()
            build = mock.MagicMock(return_value=engine)
            audio, status, _ = on_generate(
                caption="test",
                lyrics_text="[Verse]\nHello",
                instrumental=False,
                language="unknown",
                bpm_text="",
                keyscale="",
                preset_key="quick",
                seed=-1,
                engine_state=None,
                build_engine_fn=build,
                progress=None,
            )
        self.assertIsNotNone(audio)

    def test_progress_not_called_on_engine_error(self):
        """When engine.initialize raises, only the init-phase progress fired (no generate-phase)."""
        from synbai.engine.guard import MissingModelsError as MME
        fake_engine = mock.MagicMock()
        fake_engine.is_ready = False
        fake_engine.initialize.side_effect = MME(["vae"])
        progress = mock.MagicMock()
        from synbai.ui.generate_tab import on_generate
        audio, status, _ = on_generate(
            caption="test",
            lyrics_text="[Verse]\nHello",
            instrumental=False,
            language="unknown",
            bpm_text="",
            keyscale="",
            preset_key="quick",
            seed=-1,
            engine_state=None,
            build_engine_fn=mock.MagicMock(return_value=fake_engine),
            progress=progress,
        )
        self.assertIsNone(audio)
        fractions = [call.args[0] for call in progress.call_args_list if call.args]
        # Init-phase progress (0.05) may have fired; generate-phase (≥0.15) and
        # completion (1.0) must NOT fire when the engine errors before generate.
        self.assertFalse(any(f >= 0.15 for f in fractions), f"generate-phase progress fired on error: {fractions}")
        self.assertNotIn(1.0, fractions, "progress(1.0) must not fire on engine error")


if __name__ == "__main__":
    unittest.main()
