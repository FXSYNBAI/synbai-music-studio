"""Unit tests for generation presets."""

import unittest

from synbai.engine.presets import (
    DEFAULT_PRESET,
    PRESETS,
    apply_preset,
    get_preset,
)


class PresetsTests(unittest.TestCase):
    """Preset lookup, defaults, and VRAM adjustment."""

    def test_all_presets_have_valid_fields(self):
        """Every preset has a name, description, and positive steps."""
        for key, p in PRESETS.items():
            self.assertTrue(p.name)
            self.assertTrue(p.description)
            self.assertGreater(p.inference_steps, 0)
            self.assertGreater(p.duration_s, 0)

    def test_default_preset_exists(self):
        """The default preset is in the dict."""
        self.assertIn(DEFAULT_PRESET, PRESETS)

    def test_get_preset_valid(self):
        p = get_preset("quick")
        self.assertEqual(p.name, "Quick")

    def test_get_preset_invalid(self):
        with self.assertRaises(KeyError):
            get_preset("nonexistent")

    def test_apply_preset_caps_batch_on_8gb(self):
        """On 8 GB VRAM, batch is capped at 1."""
        from synbai.engine.presets import Preset
        big_batch = Preset(name="T", description="T", batch_size=4)
        adjusted = apply_preset(big_batch, vram_gib=7.93)
        self.assertEqual(adjusted.batch_size, 1)

    def test_apply_preset_no_change_on_large_vram(self):
        """On 16 GB VRAM, batch stays as-is."""
        from synbai.engine.presets import Preset
        big_batch = Preset(name="T", description="T", batch_size=4)
        adjusted = apply_preset(big_batch, vram_gib=16.0)
        self.assertEqual(adjusted.batch_size, 4)

    def test_preset_is_frozen(self):
        """Presets are immutable."""
        p = get_preset("standard")
        with self.assertRaises(AttributeError):
            p.name = "hacked"


if __name__ == "__main__":
    unittest.main()
