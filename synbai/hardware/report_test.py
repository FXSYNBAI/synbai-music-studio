"""Unit tests for synbai.hardware.report rendering."""

import json
import unittest

from synbai.hardware.report import to_json, to_text

SAMPLE = {
    "schema_version": 1,
    "gpu": {"cuda_available": True, "arch_list": ["sm_90", "sm_120"], "vram_total_gib": 7.93},
    "nvidia_driver": None,
}


class ReportTests(unittest.TestCase):
    """JSON and text renderings of a diagnostic record."""

    def test_json_round_trip(self):
        """JSON output parses back to the same record."""
        self.assertEqual(json.loads(to_json(SAMPLE)), SAMPLE)

    def test_text_flattens_nested_keys_and_lists(self):
        """Nested keys are dotted and lists are comma-joined."""
        text = to_text(SAMPLE)
        self.assertIn("gpu.vram_total_gib: 7.93", text)
        self.assertIn("gpu.arch_list: sm_90, sm_120", text)

    def test_none_rendered_as_na(self):
        """Edge case: missing values are shown as n/a instead of None."""
        self.assertIn("nvidia_driver: n/a", to_text(SAMPLE))

    def test_json_is_deterministic(self):
        """Same record always renders identically (sorted keys)."""
        self.assertEqual(to_json(SAMPLE), to_json(dict(reversed(list(SAMPLE.items())))))


if __name__ == "__main__":
    unittest.main()
