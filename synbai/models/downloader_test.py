"""Unit tests for the verified downloader using a fake hub (no network)."""

import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace

from synbai.models.downloader import DownloadCancelled, IntegrityError, download_model, with_retries
from synbai.models.fakes import FILES, FakeHub, make_entry
from synbai.models.storage import InsufficientSpaceError, ModelStore

BIG = 10 ** 12


class DownloaderTests(unittest.TestCase):
    """Download, resume, retry, integrity and cancellation."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = ModelStore(Path(self.tmp.name), free_bytes=lambda p: BIG)
        self.entry = make_entry()
        self.sleeps = []

    def tearDown(self):
        self.tmp.cleanup()

    def _download(self, hub, **kw):
        return download_model(self.entry, self.store, hub, token="tok", sleep=self.sleeps.append, base_delay=1.0, **kw)

    def test_success_commits_all_files_and_cleans_staging(self):
        """Success path: all files land in the target dir with pinned revision; staging removed."""
        hub = FakeHub()
        result = self._download(hub)
        final = self.store.model_dir(self.entry)
        self.assertEqual(sorted(p.name for p in final.iterdir()), sorted(FILES))
        self.assertEqual({rev for _, rev, _ in hub.calls}, {self.entry.revision})
        self.assertTrue(all(path.startswith("sub/") for path, _, _ in hub.calls))
        self.assertFalse(self.store.staging_dir(self.entry).exists())
        self.assertEqual(result.skipped, 0)

    def test_installed_model_is_not_refetched(self):
        """Non-target: a valid installation triggers no network calls."""
        self._download(FakeHub())
        hub = FakeHub()
        self.assertEqual(self._download(hub).skipped, len(FILES))
        self.assertEqual(hub.calls, [])

    def test_retry_with_exponential_backoff(self):
        """Transient OSErrors are retried with 1s, 2s backoff, then succeed."""
        self._download(FakeHub(fail_times=2))
        self.assertEqual(self.sleeps, [1.0, 2.0])

    def test_http_4xx_not_retried(self):
        """Auth/not-found errors fail immediately."""
        err = OSError("401")
        err.response = SimpleNamespace(status_code=401)
        with self.assertRaises(OSError):
            self._download(FakeHub(error=err))
        self.assertEqual(self.sleeps, [])

    def test_corrupt_file_raises_and_commits_nothing(self):
        """Regression: a checksum mismatch never reaches the final directory."""
        with self.assertRaises(IntegrityError):
            self._download(FakeHub(corrupt=("model.safetensors",)))
        self.assertFalse(self.store.model_dir(self.entry).exists())

    def test_cancel_keeps_staging_for_resume(self):
        """Cancellation stops before commit; a later run resumes without refetching staged files."""
        cancel = threading.Event()
        progress = []

        def on_progress(*args):
            progress.append(args)
            cancel.set()

        with self.assertRaises(DownloadCancelled):
            self._download(FakeHub(), progress=on_progress, cancel=cancel)
        self.assertFalse(self.store.model_dir(self.entry).exists())
        hub = FakeHub()
        self._download(hub)
        self.assertEqual(len(hub.calls), len(FILES) - 1)

    def test_insufficient_space_fails_before_fetch(self):
        """Edge case: space is checked before any download."""
        store = ModelStore(Path(self.tmp.name), free_bytes=lambda p: 0)
        hub = FakeHub()
        with self.assertRaises(InsufficientSpaceError):
            download_model(self.entry, store, hub)
        self.assertEqual(hub.calls, [])

    def test_with_retries_gives_up(self):
        """After the last attempt the original error propagates."""
        def always_fail():
            raise OSError("down")
        with self.assertRaises(OSError):
            with_retries(always_fail, attempts=3, base_delay=0.5, sleep=self.sleeps.append)
        self.assertEqual(self.sleeps, [0.5, 1.0])


if __name__ == "__main__":
    unittest.main()
