"""Tests for signed manifests, verified downloads and rollback-safe swaps."""

from datetime import datetime, timezone
import hashlib
from io import BytesIO
from pathlib import Path
import tempfile
import unittest

from synbai.licensing.tokens import generate_keypair
from synbai.updater.download import download_verified
from synbai.updater.manifest import Payload, ReleaseManifest
from synbai.updater.signing import sign_manifest, verify_manifest
from synbai.updater.swap import apply_staged_update, rollback_update


def manifest(data: bytes = b"release") -> ReleaseManifest:
    """Create deterministic valid update metadata."""
    return ReleaseManifest(
        1, "1.1.0", "1.0.0", "2026-11-30", "stable",
        datetime(2026, 11, 30, tzinfo=timezone.utc).isoformat(),
        Payload("https://downloads.example/release.zip", len(data), hashlib.sha256(data).hexdigest()),
    )


class UpdaterTests(unittest.TestCase):
    """Cover successful updates and integrity/compatibility regressions."""

    def test_manifest_signature_and_compatibility(self) -> None:
        """Accept only signed, newer releases on the selected channel."""
        private, public = generate_keypair()
        release = manifest()
        signature = sign_manifest(release, private)
        self.assertTrue(verify_manifest(release, signature, public))
        self.assertTrue(release.supports("1.0.0", "stable"))
        self.assertFalse(release.supports("1.0.0", "beta"))
        self.assertFalse(release.supports("2.0.0", "stable"))

    def test_manifest_rejects_http_and_unknown_fields(self) -> None:
        """Reject downgrade-prone transport and schema extension ambiguity."""
        with self.assertRaises(ValueError):
            Payload("http://downloads.example/a", 1, "0" * 64)
        raw = b'{"schema_version":1,"unexpected":true}'
        with self.assertRaises(ValueError):
            ReleaseManifest.from_json(raw)

    def test_download_is_atomic_and_verified(self) -> None:
        """Publish a payload only after its size and digest match."""
        data = b"verified-release"
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "update.zip"
            result = download_verified(manifest(data).payload, target, lambda _: BytesIO(data))
            self.assertEqual(result.read_bytes(), data)
            self.assertFalse(target.with_suffix(".zip.part").exists())

    def test_bad_download_leaves_no_partial_or_target(self) -> None:
        """Delete partial data when integrity verification fails."""
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "update.zip"
            with self.assertRaises(ValueError):
                download_verified(manifest(b"expected").payload, target, lambda _: BytesIO(b"bad"))
            self.assertFalse(target.exists())
            self.assertFalse(target.with_suffix(".zip.part").exists())

    def test_apply_and_manual_rollback(self) -> None:
        """Keep one prior version available for health-check rollback."""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            live, staged, backup, failed = (root / name for name in ("live", "staged", "backup", "failed"))
            live.mkdir(); staged.mkdir()
            (live / "version").write_text("old", encoding="utf-8")
            (staged / "version").write_text("new", encoding="utf-8")
            apply_staged_update(staged, live, backup)
            self.assertEqual((live / "version").read_text(encoding="utf-8"), "new")
            rollback_update(live, backup, failed)
            self.assertEqual((live / "version").read_text(encoding="utf-8"), "old")


if __name__ == "__main__":
    unittest.main()
