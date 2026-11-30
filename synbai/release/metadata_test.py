"""Tests for deterministic release checksums and SBOM shape."""

from pathlib import Path
import tempfile
import unittest

from synbai.release.metadata import python_sbom, sha256_file, write_checksums


class ReleaseMetadataTests(unittest.TestCase):
    """Verify release metadata without external tools or network access."""

    def test_checksum_file_is_stable(self) -> None:
        """Generate sorted checksum lines for immutable artifacts."""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            b, a, output = root / "b.bin", root / "a.bin", root / "SHA256SUMS"
            b.write_bytes(b"b"); a.write_bytes(b"a")
            write_checksums([b, a], output)
            lines = output.read_text(encoding="utf-8").splitlines()
            self.assertTrue(lines[0].endswith("*a.bin"))
            self.assertEqual(lines[0].split()[0], sha256_file(a))

    def test_sbom_has_sorted_package_identity(self) -> None:
        """Expose package name/version/license fields for final audit."""
        sbom = python_sbom()
        self.assertEqual(sbom["schema"], "synbai-python-sbom-v1")
        self.assertTrue(sbom["packages"])
        self.assertTrue(all({"name", "version", "license"} <= set(item) for item in sbom["packages"]))


if __name__ == "__main__":
    unittest.main()
