"""Unit tests for lyrics validation and formatting."""

import unittest

from synbai.engine.lyrics import (
    INSTRUMENTAL_TAG,
    MAX_CAPTION_CHARS,
    MAX_LYRICS_CHARS,
    format_for_engine,
    validate_caption,
    validate_lyrics,
)


class ValidateLyricsTests(unittest.TestCase):
    """Lyrics validation: length, sections, instrumental."""

    def test_empty_is_instrumental(self):
        """Empty text is treated as instrumental."""
        r = validate_lyrics("")
        self.assertTrue(r.valid)
        self.assertTrue(r.is_instrumental)

    def test_instrumental_tag(self):
        """The [Instrumental] tag alone is valid."""
        r = validate_lyrics("[Instrumental]")
        self.assertTrue(r.valid)
        self.assertTrue(r.is_instrumental)
        self.assertEqual(r.sections_found, ["[Instrumental]"])

    def test_valid_lyrics_with_sections(self):
        """Standard lyrics with known sections pass without warnings."""
        text = "[Verse]\nHello world\n[Chorus]\nLa la la"
        r = validate_lyrics(text)
        self.assertTrue(r.valid)
        self.assertFalse(r.is_instrumental)
        self.assertIn("[Verse]", r.sections_found)
        self.assertIn("[Chorus]", r.sections_found)
        self.assertEqual(r.warnings, [])

    def test_unknown_section_warns(self):
        """Unknown section tags produce a warning but are still valid."""
        r = validate_lyrics("[Rap]\nYo yo")
        self.assertTrue(r.valid)
        self.assertIn("[Rap]", r.sections_found)
        self.assertTrue(any("Unknown" in w for w in r.warnings))

    def test_too_long_is_invalid(self):
        """Lyrics over MAX_LYRICS_CHARS are invalid."""
        r = validate_lyrics("x" * (MAX_LYRICS_CHARS + 1))
        self.assertFalse(r.valid)
        self.assertTrue(any("exceed" in e for e in r.errors))

    def test_instrumental_mixed_warns(self):
        """[Instrumental] mixed with vocal sections warns."""
        r = validate_lyrics("[Verse]\nHello\n[Instrumental]")
        self.assertTrue(r.valid)
        self.assertTrue(any("mixed" in w for w in r.warnings))


class ValidateCaptionTests(unittest.TestCase):
    """Caption validation."""

    def test_valid_caption(self):
        self.assertIsNone(validate_caption("A chill lo-fi beat"))

    def test_too_long(self):
        err = validate_caption("x" * (MAX_CAPTION_CHARS + 1))
        self.assertIsNotNone(err)
        self.assertIn("exceed", err)


class FormatTests(unittest.TestCase):
    """Engine formatting."""

    def test_instrumental_flag(self):
        self.assertEqual(format_for_engine("some text", instrumental=True), INSTRUMENTAL_TAG)

    def test_empty_becomes_instrumental(self):
        self.assertEqual(format_for_engine("  "), INSTRUMENTAL_TAG)

    def test_normal_text_stripped(self):
        self.assertEqual(format_for_engine("  Hello  "), "Hello")


if __name__ == "__main__":
    unittest.main()
