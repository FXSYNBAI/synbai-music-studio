"""Regression tests for the Synbai legal-document release gate."""

from pathlib import Path
import unittest

from synbai.ui.about import ATTRIBUTION

ROOT = Path(__file__).resolve().parents[1]
LEGAL_DIR = ROOT / "docs" / "synbai"
REQUIRED = (
    "THIRD_PARTY_NOTICES.md",
    "OPEN_SOURCE_LICENSES.md",
    "MODEL_LICENSES.md",
    "ATTRIBUTION.md",
    "SYNBAI_EULA_DRAFT.md",
)


class LegalPackageTests(unittest.TestCase):
    """Keep attribution, notices and unresolved-license gates explicit."""

    def test_required_documents_exist_and_require_review(self) -> None:
        """Require every Stage 7 document and a visible legal-review marker."""
        for name in REQUIRED:
            text = (LEGAL_DIR / name).read_text(encoding="utf-8")
            self.assertTrue(text.strip(), name)
            self.assertIn("review", text.lower(), name)

    def test_original_mit_notice_is_preserved(self) -> None:
        """Keep the original copyright and permission clause unchanged."""
        source = (ROOT / "LICENSE").read_text(encoding="utf-8")
        bundle = (LEGAL_DIR / "OPEN_SOURCE_LICENSES.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("Copyright (c) 2026 ACEStep", source)
        self.assertIn("Copyright (c) 2026 ACEStep", bundle)
        self.assertIn("Permission is hereby granted, free of charge", bundle)

    def test_attribution_and_model_gate_are_explicit(self) -> None:
        """Prevent hidden attribution or accidental model redistribution."""
        attribution = (LEGAL_DIR / "ATTRIBUTION.md").read_text(encoding="utf-8")
        models = (LEGAL_DIR / "MODEL_LICENSES.md").read_text(encoding="utf-8")
        self.assertIn(ATTRIBUTION, attribution.replace("\n> ", " "))
        self.assertIn("UNRESOLVED - direct download only", models)
        self.assertIn("must not mirror or bundle", models)


if __name__ == "__main__":
    unittest.main()
