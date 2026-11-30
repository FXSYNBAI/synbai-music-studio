"""CLI: ``python -m synbai.models <command>``.

Commands: list | profiles [--vram GiB] | verify IDS | accept IDS | download IDS |
remove ID | import-dir ID PATH | import-hf-cache ID | set-storage PATH | offline on|off.
``IDS`` may be model ids or ``profile:<fast|balanced|max>``.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import List, Optional

from synbai.models.catalog import load_catalog
from synbai.models.manager import ModelManager
from synbai.models.profiles import PROFILES, describe
from synbai.models.settings import default_settings_path


def _expand(ids: List[str]) -> List[str]:
    """Expand ``profile:<name>`` tokens into model ids, preserving order without duplicates."""
    out: List[str] = []
    for token in ids:
        names = PROFILES[token.split(":", 1)[1]].models if token.startswith("profile:") else [token]
        out += [n for n in names if n not in out]
    return out


def _progress(model_id: str, path: str, done: int, total: int) -> None:
    """Print a one-line progress update."""
    print(f"  {model_id}: {path}  {done / 1e9:.2f}/{total / 1e9:.2f} GB")


def main(argv: Optional[List[str]] = None) -> int:
    """Dispatch a Model Manager command; returns a process exit code."""
    p = argparse.ArgumentParser(description="Synbai Model Manager")
    p.add_argument("command")
    p.add_argument("args", nargs="*")
    p.add_argument("--vram", type=float, default=None)
    a = p.parse_args(argv)
    settings = default_settings_path()
    mgr = ModelManager(load_catalog(), settings, settings.with_name("licenses_accepted.json"))
    cmd, args = a.command, a.args
    if cmd == "list":
        for m in mgr.catalog.models.values():
            print(f"{m.id:13} {m.total_bytes / 1e9:6.2f} GB  {m.license:10} {m.license_status:30} {m.repo}@{m.revision[:8]}")
    elif cmd == "profiles":
        print(json.dumps(describe(mgr.catalog, a.vram or 0.0), indent=1))
    elif cmd == "verify":
        reports = mgr.verify(_expand(args))
        for mid, r in reports.items():
            print(f"{mid}: {'OK' if r.ok else 'PROBLEMS ' + ', '.join(r.problems)}")
        return 0 if all(r.ok for r in reports.values()) else 1
    elif cmd == "accept":
        for mid in _expand(args):
            e = mgr.catalog.get(mid)
            print(f"Accepting {e.license} ({e.license_status}) for {mid}: {e.license_url}")
            mgr.ledger.accept(e, mgr.catalog.version)
    elif cmd == "download":
        for r in mgr.download(_expand(args), progress=_progress):
            print(f"{r.model_id}: {len(r.downloaded)} files downloaded, {r.skipped} already valid")
    elif cmd == "remove":
        print("removed" if mgr.remove(args[0]) else "not installed")
    elif cmd in ("import-dir", "import-hf-cache"):
        r = mgr.import_dir(args[0], Path(args[1])) if cmd == "import-dir" else mgr.import_hf_cache(args[0])
        print(json.dumps(r.__dict__, indent=1))
    elif cmd == "set-storage":
        print("moved:", mgr.change_storage(Path(args[0])))
    elif cmd == "offline":
        mgr.set_offline(args[0] == "on")
    else:
        p.error(f"unknown command {cmd}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
