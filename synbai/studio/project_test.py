"""Unit tests for album project persistence."""
import tempfile
import unittest
from pathlib import Path
from .project import AlbumProject

class AlbumProjectTests(unittest.TestCase):
    """Verify local project creation and round-trip persistence."""
    def test_round_trip(self) -> None:
        project = AlbumProject("Dacia Vie", artist="SYNBAI", genre="Folk")
        project.add_track("Intro", lyrics="Lumina se ridică")
        with tempfile.TemporaryDirectory() as folder:
            path = project.save(Path(folder) / "album.json")
            loaded = AlbumProject.load(path)
        self.assertEqual(loaded.tracks[0].lyrics, "Lumina se ridică")

    def test_empty_title_rejected(self) -> None:
        with self.assertRaises(ValueError):
            AlbumProject("Album").add_track(" ")
