"""Unit tests for catalog loading/validation, integrity helpers and license ledger."""

import dataclasses
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from synbai.models.catalog import CatalogError, catalog_from_dict, load_catalog
from synbai.models.fakes import make_entry
from synbai.models.integrity import HASH_MISMATCH, MISSING, OK, SIZE_MISMATCH, check_file, git_blob_sha1
from synbai.models.licenses import LicenseLedger, LicenseNotAcceptedError
from synbai.models.profiles import PROFILES


class CatalogTests(unittest.TestCase):
    """The shipped catalog must be pinned and complete."""

    def test_shipped_catalog_is_pinned_and_covers_profiles(self):
        """Success path: every model is pinned; every profile model exists."""
        cat = load_catalog()
        self.assertTrue(all(len(m.revision) == 40 for m in cat.models.values()))
        for profile in PROFILES.values():
            for mid in profile.models:
                cat.get(mid)

    def test_unpinned_revision_rejected(self):
        """Regression: branch names like 'main' are not accepted as revisions."""
        raw = dataclasses.asdict(make_entry())
        raw["revision"] = "main"
        with self.assertRaises(CatalogError):
            catalog_from_dict({"version": "x", "models": [raw]})

    def test_path_traversal_and_duplicates_rejected(self):
        """Edge cases: '..' paths and duplicate ids are invalid."""
        raw = dataclasses.asdict(make_entry())
        bad = json.loads(json.dumps(raw))
        bad["files"][0]["path"] = "../evil.bin"
        with self.assertRaises(CatalogError):
            catalog_from_dict({"version": "x", "models": [bad]})
        with self.assertRaises(CatalogError):
            catalog_from_dict({"version": "x", "models": [raw, raw]})


class IntegrityTests(unittest.TestCase):
    """File checks against sha256 / git blob ids."""

    def test_git_blob_sha1_matches_git(self):
        """Known git blob id for b'hello\\n'."""
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "f"
            p.write_bytes(b"hello\n")
            self.assertEqual(git_blob_sha1(p), "ce013625030ba8dba906f756967f9e9ca394464a")

    def test_statuses(self):
        """OK, missing, size and hash mismatches; engine-managed files need presence only."""
        entry = make_entry()
        by_name = {f.path: f for f in entry.files}
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "model.safetensors").write_bytes(b"weights-" * 64)
            self.assertEqual(check_file(d / "model.safetensors", by_name["model.safetensors"]), OK)
            self.assertEqual(check_file(d / "config.json", by_name["config.json"]), MISSING)
            (d / "config.json").write_bytes(b"x")
            self.assertEqual(check_file(d / "config.json", by_name["config.json"]), SIZE_MISMATCH)
            (d / "model.safetensors").write_bytes(b"Weights-" * 64)
            self.assertEqual(check_file(d / "model.safetensors", by_name["model.safetensors"]), HASH_MISMATCH)
            (d / "modeling_x.py").write_bytes(b"rewritten by engine")
            self.assertEqual(check_file(d / "modeling_x.py", by_name["modeling_x.py"]), OK)


class LicenseLedgerTests(unittest.TestCase):
    """Acceptance is recorded per exact revision and license."""

    def test_accept_is_idempotent_and_revision_specific(self):
        """Accepting twice keeps one record; a new revision needs new acceptance."""
        with tempfile.TemporaryDirectory() as tmp:
            ledger = LicenseLedger(Path(tmp) / "l.json", clock=lambda: "T")
            entry = make_entry()
            with self.assertRaises(LicenseNotAcceptedError):
                ledger.require(entry)
            ledger.accept(entry, "v1")
            ledger.accept(entry, "v1")
            ledger.require(entry)
            data = json.loads((Path(tmp) / "l.json").read_text())
            self.assertEqual(len(data["accepted"]), 1)
            self.assertEqual(data["accepted"][0]["revision"], entry.revision)
            self.assertFalse(ledger.is_accepted(dataclasses.replace(entry, revision="b" * 40)))


if __name__ == "__main__":
    unittest.main()
