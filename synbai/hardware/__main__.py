"""CLI: ``python -m synbai.hardware [--json] [--out PATH]``."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import List, Optional

from synbai.hardware.probe import collect_hardware_info
from synbai.hardware.report import to_json, to_text


def main(argv: Optional[List[str]] = None) -> int:
    """Print the diagnostic (text by default) and optionally write it to a file."""
    parser = argparse.ArgumentParser(description="Synbai hardware diagnostic (no personal data).")
    parser.add_argument("--json", action="store_true", help="Output JSON instead of text.")
    parser.add_argument("--out", type=Path, default=None, help="Also write the output to this file.")
    args = parser.parse_args(argv)

    info = collect_hardware_info()
    rendered = to_json(info) if args.json else to_text(info)
    print(rendered)
    if args.out is not None:
        args.out.write_text(rendered + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
