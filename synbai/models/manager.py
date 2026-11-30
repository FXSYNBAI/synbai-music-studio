"""ModelManager facade: status, verify, download, repair, remove, import, storage moves.

Hugging Face tokens are obtained from huggingface_hub (``HF_TOKEN`` or its own login
store), passed only to Hugging Face, and never written by Synbai.
"""

from __future__ import annotations

import shutil
import threading
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence

from synbai.models import downloader, importer
from synbai.models.catalog import Catalog
from synbai.models.integrity import ModelReport, verify_model
from synbai.models.licenses import LicenseLedger
from synbai.models.settings import ManagerSettings, load_settings, save_settings
from synbai.models.storage import ModelStore


class OfflineModeError(RuntimeError):
    """Raised when a network operation is requested in offline mode."""


def default_token() -> Optional[str]:
    """Token from huggingface_hub's own sources (env or HF login); never persisted here."""
    from huggingface_hub import get_token

    return get_token()


class ModelManager:
    """High-level model operations over a catalog, settings file and license ledger."""

    def __init__(self, catalog: Catalog, settings_path: Path, ledger_path: Path,
                 fetch: downloader.Fetch = downloader.hf_fetch,
                 token_provider: Callable[[], Optional[str]] = default_token,
                 free_bytes: Optional[Callable[[Path], int]] = None):
        self.catalog = catalog
        self.settings_path = Path(settings_path)
        self.settings: ManagerSettings = load_settings(self.settings_path)
        self.ledger = LicenseLedger(ledger_path)
        self._fetch, self._token_provider, self._free_bytes = fetch, token_provider, free_bytes

    @property
    def store(self) -> ModelStore:
        """Store rooted at the configured models directory."""
        root = Path(self.settings.models_root)
        return ModelStore(root, self._free_bytes) if self._free_bytes else ModelStore(root)

    def set_offline(self, offline: bool) -> None:
        """Persist offline mode."""
        self.settings.offline = offline
        save_settings(self.settings_path, self.settings)

    def verify(self, model_ids: Sequence[str]) -> Dict[str, ModelReport]:
        """Full checksum verification of installed models."""
        return {m: verify_model(self.store.model_dir(self.catalog.get(m)), self.catalog.get(m)) for m in model_ids}

    def download(self, model_ids: Sequence[str], progress: Optional[downloader.Progress] = None,
                 cancel: Optional[threading.Event] = None, **retry_kwargs) -> List[downloader.DownloadResult]:
        """Download (or repair) models; every license must be accepted first."""
        if self.settings.offline:
            raise OfflineModeError("offline mode is on; downloads are disabled")
        entries = [self.catalog.get(m) for m in model_ids]
        for entry in entries:
            self.ledger.require(entry)
        token = self._token_provider()
        return [downloader.download_model(e, self.store, self._fetch, token, progress, cancel, **retry_kwargs)
                for e in entries]

    def repair(self, model_ids: Sequence[str], **kwargs) -> List[downloader.DownloadResult]:
        """Re-fetch only missing or corrupt files (same rules as download)."""
        return self.download(model_ids, **kwargs)

    def remove(self, model_id: str) -> bool:
        """Delete an installed model (inside the models root only)."""
        return self.store.remove_model(self.catalog.get(model_id))

    def import_dir(self, model_id: str, source_model_dir: Path) -> importer.ImportResult:
        """Import verified files of one model from an existing folder."""
        return importer.import_from_dir(self.catalog.get(model_id), source_model_dir, self.store)

    def import_hf_cache(self, model_id: str, cache_dir: Optional[Path] = None) -> importer.ImportResult:
        """Import from the Hugging Face cache snapshot at the pinned revision."""
        entry = self.catalog.get(model_id)
        return importer.import_from_dir(entry, importer.hf_cache_model_dir(entry, cache_dir), self.store)

    def change_storage(self, new_root: Path, move_existing: bool = True) -> List[str]:
        """Switch the models root; optionally move installed model dirs. Returns moved ids."""
        old, new = self.store, ModelStore(Path(new_root))
        new.root.mkdir(parents=True, exist_ok=True)
        moved = []
        for entry in self.catalog.models.values():
            src, dst = old.model_dir(entry), new.model_dir(entry)
            if move_existing and src.is_dir() and not dst.exists():
                shutil.move(str(src), str(dst))
                moved.append(entry.id)
        self.settings.models_root = str(new.root)
        save_settings(self.settings_path, self.settings)
        return moved
