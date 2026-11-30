"""CLI: ``python -m synbai.benchmark --out report.json [--lm acestep-5Hz-lm-0.6B]``.

Uses only local checkpoints; exits with code 2 if any required model is missing.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import tempfile
from pathlib import Path
from typing import List, Optional

from synbai.benchmark.corpus import STANDARD_DURATIONS_S
from synbai.benchmark.session import EngineSettings, MissingModelsError, run_benchmark
from synbai.hardware.probe import collect_hardware_info

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _parse(argv: Optional[List[str]]) -> argparse.Namespace:
    """Parse command-line options."""
    p = argparse.ArgumentParser(description="Synbai reproducible benchmark (local models only).")
    p.add_argument("--out", type=Path, required=True, help="JSON report path.")
    p.add_argument("--lm", default=None, help="LM checkpoint dir name (omit for no-LM mode).")
    p.add_argument("--lm-backend", default="pt", choices=["pt", "vllm"])
    p.add_argument("--durations", type=float, nargs="+", default=list(STANDARD_DURATIONS_S))
    p.add_argument("--repeats", type=int, default=1)
    p.add_argument("--offload", action="store_true", help="offload_to_cpu")
    p.add_argument("--offload-dit", action="store_true", help="offload_dit_to_cpu")
    p.add_argument("--quantization", default=None, choices=["int8_weight_only", "fp8_weight_only", "w8a8_dynamic"])
    p.add_argument("--compile", action="store_true", help="torch.compile (off by default)")
    p.add_argument("--save-dir", type=Path, default=None, help="Keep generated audio here (default: temp, deleted).")
    return p.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    """Run the benchmark and write the JSON report; returns a process exit code."""
    args = _parse(argv)
    import psutil
    import torch

    settings = EngineSettings(
        lm_model=args.lm, lm_backend=args.lm_backend, offload_to_cpu=args.offload,
        offload_dit_to_cpu=args.offload_dit, quantization=args.quantization, compile_model=args.compile,
    )
    cuda = torch.cuda if torch.cuda.is_available() else None
    if args.save_dir is not None:
        args.save_dir.mkdir(parents=True, exist_ok=True)
    keep = contextlib.nullcontext(str(args.save_dir)) if args.save_dir else None
    with keep or tempfile.TemporaryDirectory(prefix="synbai_bench_") as save_dir:
        try:
            report = run_benchmark(
                PROJECT_ROOT, settings, collect_hardware_info(torch_module=torch), save_dir,
                args.durations, args.repeats, cuda=cuda, psutil_module=psutil,
            )
        except MissingModelsError as exc:
            print(f"ERROR: {exc}. No download was attempted.")
            return 2
    args.out.write_text(json.dumps(report.to_dict(), indent=2) + "\n", encoding="utf-8")
    print(f"Report written to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
