"""Tests for the visible About and attribution section."""

import unittest
from unittest import mock

from synbai.ui.about import ACE_STEP_SOURCE, ATTRIBUTION, add_about_section


class AboutSectionTests(unittest.TestCase):
    """Verify mandatory attribution remains visible and linked."""

    def test_mandatory_attribution_is_exact(self) -> None:
        """Keep the approved ACE-Step attribution sentence unchanged."""
        self.assertEqual(
            ATTRIBUTION,
            "Synbai Music Studio includes software derived from ACE-Step 1.5, "
            "used under the MIT License.",
        )

    @mock.patch("synbai.ui.about.gr.HTML")
    def test_about_contains_source_and_license(self, html: mock.Mock) -> None:
        """Render source and license links without replacing the app facade."""
        app = mock.MagicMock()
        self.assertIs(add_about_section(app), app)
        rendered = html.call_args.args[0]
        self.assertIn(ATTRIBUTION, rendered)
        self.assertIn(ACE_STEP_SOURCE, rendered)
        self.assertIn("MIT License", rendered)


if __name__ == "__main__":
    unittest.main()
