"""Contract tests for the declared original-to-Synbai UI capability map."""

import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MANIFEST = Path(__file__).with_name("parity_manifest.json")
ALLOWED = {"PARITY VERIFIED", "IMPLEMENTED, NOT VERIFIED", "BLOCKED", "ORIGINAL WIP"}


class ParityManifestTests(unittest.TestCase):
    """Every original capability is traceable and never silently discarded."""

    def setUp(self):
        """Load the checked-in manifest for each isolated test."""
        self.data = json.loads(MANIFEST.read_text(encoding="utf-8"))
        self.items = self.data["capabilities"]

    def test_ids_are_unique_and_sources_exist(self):
        """Stable IDs are unique and every owning original source remains present."""
        ids = [item["id"] for item in self.items]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all((ROOT / item["source"]).is_file() for item in self.items))

    def test_no_original_capability_is_marked_missing(self):
        """The parity strategy must account for every inventoried capability."""
        self.assertGreaterEqual(len(self.items), 30)
        self.assertTrue(all(item["status"] in ALLOWED for item in self.items))

    def test_verified_entries_require_a_test_reference(self):
        """A verified claim is invalid without an associated test or evidence ID."""
        verified = [item for item in self.items if item["status"] == "PARITY VERIFIED"]
        self.assertTrue(all(item.get("test") for item in verified))


if __name__ == "__main__":
    unittest.main()
