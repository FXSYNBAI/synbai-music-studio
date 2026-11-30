"""Unit tests for ModelManager, storage safety, import and profiles (fake hub, temp dirs)."""

import json
import tempfile
import unittest
from pathlib import Path

from synbai.models.catalog import load_catalog
from synbai.models.fakes import FILES, FakeHub, make_catalog, make_entry
from synbai.models.importer import hf_cache_model_dir
from synbai.models.licenses import LicenseNotAcceptedError
from synbai.models.manager import ModelManager, OfflineModeError
from synbai.models.profiles import PROFILES, compatibility, preselect
from synbai.models.settings import ManagerSettings, save_settings
from synbai.models.storage import ModelStore, UnsafePathError

BIG = 10 ** 12


class ManagerTests(unittest.TestCase):
    """Facade behaviour with license, offline, token and storage rules."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.settings_path, self.ledger_path = base / "cfg" / "settings.json", base / "cfg" / "lic.json"
        save_settings(self.settings_path, ManagerSettings(models_root=str(base / "models")))
        self.hub = FakeHub()
        self.mgr = ModelManager(make_catalog(), self.settings_path, self.ledger_path, fetch=self.hub,
                                token_provider=lambda: "hf_SECRET", free_bytes=lambda p: BIG)

    def tearDown(self):
        self.tmp.cleanup()

    def _accept(self):
        self.mgr.ledger.accept(self.mgr.catalog.get("m1"), "test")

    def test_download_after_acceptance_and_token_never_persisted(self):
        """Success path: download works; token goes to the hub only, never to disk."""
        self._accept()
        self.mgr.download(["m1"])
        self.assertTrue(self.mgr.verify(["m1"])["m1"].ok)
        self.assertTrue(all(tok == "hf_SECRET" for _, _, tok in self.hub.calls))
        for path in Path(self.tmp.name, "cfg").iterdir():
            self.assertNotIn("hf_SECRET", path.read_text())

    def test_download_requires_license(self):
        """Regression: no acceptance means no network call."""
        with self.assertRaises(LicenseNotAcceptedError):
            self.mgr.download(["m1"])
        self.assertEqual(self.hub.calls, [])

    def test_offline_mode_blocks_download_but_not_verify(self):
        """Offline: downloads refused, verification still available."""
        self._accept()
        self.mgr.set_offline(True)
        with self.assertRaises(OfflineModeError):
            self.mgr.download(["m1"])
        self.assertFalse(self.mgr.verify(["m1"])["m1"].ok)

    def test_repair_refetches_only_corrupt_file(self):
        """Repair downloads just the damaged file."""
        self._accept()
        self.mgr.download(["m1"])
        (self.mgr.store.model_dir(self.mgr.catalog.get("m1")) / "config.json").write_bytes(b"broken!!!")
        self.hub.calls.clear()
        self.mgr.repair(["m1"])
        self.assertEqual([c[0] for c in self.hub.calls], ["sub/config.json"])

    def test_import_dir_copies_valid_and_rejects_corrupt(self):
        """Import verifies each file; sources are left untouched."""
        src = Path(self.tmp.name, "src")
        src.mkdir()
        for name, data in FILES.items():
            (src / name).write_bytes(data if name != "config.json" else b"bad")
        result = self.mgr.import_dir("m1", src)
        self.assertIn("model.safetensors", result.imported)
        self.assertTrue(any(r.startswith("config.json") for r in result.rejected))
        self.assertTrue((src / "model.safetensors").exists())

    def test_change_storage_moves_models_and_persists(self):
        """Models move to the new root and the setting is saved."""
        self._accept()
        self.mgr.download(["m1"])
        new_root = Path(self.tmp.name, "elsewhere")
        self.assertEqual(self.mgr.change_storage(new_root), ["m1"])
        self.assertEqual(json.loads(self.settings_path.read_text())["models_root"], str(new_root.resolve()))
        self.assertTrue(self.mgr.verify(["m1"])["m1"].ok)

    def test_remove_and_unsafe_delete(self):
        """Remove deletes the model; deleting outside the root is refused."""
        self._accept()
        self.mgr.download(["m1"])
        self.assertTrue(self.mgr.remove("m1"))
        self.assertFalse(self.mgr.remove("m1"))
        with self.assertRaises(UnsafePathError):
            self.mgr.store.safe_rmtree(Path(self.tmp.name))


class ProfileTests(unittest.TestCase):
    """Profile compatibility and preselection on the measured hardware."""

    def test_rtx5050_preselects_fast_only(self):
        """Fast fits 7.93 GiB and is preselected; Balanced/Max are marked incompatible."""
        hw = {"gpu": {"cuda_available": True, "compute_capability": "12.0", "vram_total_gib": 7.93}}
        self.assertEqual(preselect(hw), "fast")
        self.assertTrue(compatibility(PROFILES["fast"], 7.93)[0])
        self.assertFalse(compatibility(PROFILES["balanced"], 7.93)[0])
        self.assertFalse(compatibility(PROFILES["max"], 7.93)[0])

    def test_other_hardware_gets_no_preselection(self):
        """Non-target: unconfirmed hardware is not preselected."""
        self.assertIsNone(preselect({"gpu": {"cuda_available": False}}))

    def test_hf_cache_path_uses_pinned_revision(self):
        """The cache import path points at the pinned snapshot and subdir."""
        e = make_entry()
        path = hf_cache_model_dir(e, Path("C:/cache"))
        self.assertEqual(path.parts[-3:], ("snapshots", e.revision, "sub"))
        self.assertEqual(len(load_catalog().get("lm-0.6b").revision), 40)


if __name__ == "__main__":
    unittest.main()
