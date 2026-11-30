"""Local record of license acceptance (proof of which license version was accepted).

Stores only model id, repo, pinned revision, license id/URL/status, catalog version
and a UTC timestamp. Never stores tokens or personal data.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List

from synbai.models.catalog import ModelEntry


def _now_utc() -> str:
    """Current UTC time in ISO format."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class LicenseNotAcceptedError(PermissionError):
    """Raised when a download is attempted without recorded license acceptance."""


class LicenseLedger:
    """JSON-file ledger of accepted model licenses."""

    def __init__(self, path: Path, clock: Callable[[], str] = _now_utc):
        self.path = Path(path)
        self._clock = clock

    def _load(self) -> List[Dict[str, Any]]:
        """Read all records (empty list if the file does not exist yet)."""
        if not self.path.is_file():
            return []
        return list(json.loads(self.path.read_text(encoding="utf-8")).get("accepted", []))

    def _save(self, records: List[Dict[str, Any]]) -> None:
        """Write records atomically."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"accepted": records}, indent=1), encoding="utf-8")
        os.replace(tmp, self.path)

    @staticmethod
    def _key(entry: ModelEntry) -> Dict[str, str]:
        """Fields that identify the exact license version accepted."""
        return {"model_id": entry.id, "repo": entry.repo, "revision": entry.revision,
                "license": entry.license, "license_url": entry.license_url, "license_status": entry.license_status}

    def accept(self, entry: ModelEntry, catalog_version: str) -> Dict[str, Any]:
        """Record acceptance for ``entry`` at its pinned revision; idempotent."""
        records = self._load()
        key = self._key(entry)
        for rec in records:
            if all(rec.get(k) == v for k, v in key.items()):
                return rec
        rec = {**key, "catalog_version": catalog_version, "accepted_utc": self._clock()}
        records.append(rec)
        self._save(records)
        return rec

    def is_accepted(self, entry: ModelEntry) -> bool:
        """True if this exact model revision + license was accepted."""
        key = self._key(entry)
        return any(all(r.get(k) == v for k, v in key.items()) for r in self._load())

    def require(self, entry: ModelEntry) -> None:
        """Raise LicenseNotAcceptedError unless accepted."""
        if not self.is_accepted(entry):
            raise LicenseNotAcceptedError(f"license for {entry.id} ({entry.license}, {entry.license_url}) not accepted")
