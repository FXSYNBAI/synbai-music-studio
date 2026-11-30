"""Tests for the full Synbai UI composition and branding boundary."""

import unittest
from unittest import mock

from synbai.ui.full_app import LOGO_PATH, apply_logo, synbai_branding


class BrandingTests(unittest.TestCase):
    """Branding is visible during construction and restored afterwards."""

    def test_branding_is_scoped(self):
        """Original ACE-Step translations remain unchanged after composition."""
        from acestep.ui.gradio.i18n import get_i18n

        i18n = get_i18n("en")
        original = i18n.t("app.title")
        with synbai_branding("en"):
            self.assertEqual(i18n.t("app.title"), "Synbai Music Studio")
        self.assertEqual(i18n.t("app.title"), original)

    def test_branding_restores_after_error(self):
        """An exception during UI construction cannot leak branding globally."""
        from acestep.ui.gradio.i18n import get_i18n

        i18n = get_i18n("en")
        original = i18n.t("app.subtitle")
        with self.assertRaises(RuntimeError):
            with synbai_branding("en"):
                raise RuntimeError("boom")
        self.assertEqual(i18n.t("app.subtitle"), original)

    def test_exact_logo_is_embedded_in_header_css(self):
        """Use the committed original PNG without changing UI wiring."""
        app = mock.MagicMock(css=".existing {}")
        self.assertIs(apply_logo(app), app)
        self.assertIn(".main-header::before", app.css)
        self.assertIn("data:image/png;base64,", app.css)
        self.assertTrue(LOGO_PATH.is_file())


class FullAppWiringTests(unittest.TestCase):
    """The facade delegates to the original full UI with real handlers."""

    @mock.patch("synbai.ui.about.add_about_section", side_effect=lambda app: app)
    @mock.patch("synbai.ui.full_app.apply_logo", side_effect=lambda app: app)
    @mock.patch("acestep.ui.gradio.create_gradio_interface")
    @mock.patch("acestep.dataset_handler.DatasetHandler")
    @mock.patch("acestep.llm_inference.LLMHandler")
    @mock.patch("acestep.handler.AceStepHandler")
    def test_full_builder_receives_all_handlers(
        self, dit, lm, dataset, builder, apply_brand, add_about
    ):
        """Generation, LM, dataset, results, and training share original wiring."""
        from synbai.ui.full_app import create_full_app

        expected = mock.sentinel.demo
        builder.return_value = expected
        result = create_full_app(language="en", init_params={"service_mode": False})
        self.assertIs(result, expected)
        builder.assert_called_once_with(
            dit.return_value,
            lm.return_value,
            dataset.return_value,
            init_params={"service_mode": False},
            language="en",
        )
        add_about.assert_called_once_with(expected)
        apply_brand.assert_called_once_with(expected)


if __name__ == "__main__":
    unittest.main()
