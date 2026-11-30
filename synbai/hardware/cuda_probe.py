"""CLI: ``python -m synbai.hardware.cuda_probe [--out FILE]``.

Runs every probe in the *current* interpreter (so it can validate any runtime profile)
and prints a JSON report. Exit code 0 only if all probes pass.
"""

from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from synbai.hardware import cuda_checks as checks


def check_audio_save(torch: Any) -> str:
    """Save WAV and FLAC through ACE-Step's own AudioSaver and read them back."""
    import soundfile

    from acestep.audio_utils import AudioSaver

    audio = torch.zeros(2, 48000).uniform_(-0.1, 0.1)
    with tempfile.TemporaryDirectory() as tmp:
        frames = []
        for fmt in ("wav", "flac"):
            path = AudioSaver(default_format=fmt).save_audio(audio, str(Path(tmp) / f"probe.{fmt}"), 48000, fmt)
            frames.append(f"{fmt}:{soundfile.info(str(path)).frames}")
    return ", ".join(frames)


def probe_plan() -> List[Tuple[str, Callable[[Any], str]]]:
    """Ordered list of (name, probe) pairs; device first so later failures are meaningful."""
    return [
        ("device", checks.check_device),
        ("kernel_sm", checks.check_kernel),
        ("matmul_bf16", checks.check_matmul_bf16),
        ("matmul_fp16", checks.check_matmul_fp16),
        ("tf32", checks.check_tf32),
        ("sdpa_bf16", checks.check_sdpa),
        ("audio_save", check_audio_save),
    ]


def run_all(torch: Any) -> Dict[str, Any]:
    """Run every probe; return a report with ``all_ok`` and per-probe results."""
    results = [checks.run_probe(name, lambda fn=fn: fn(torch)) for name, fn in probe_plan()]
    return {
        "torch_version": str(torch.__version__),
        "torch_cuda_runtime": torch.version.cuda,
        "all_ok": all(r.ok for r in results),
        "probes": [r.to_dict() for r in results],
    }


def main(argv: Optional[List[str]] = None) -> int:
    """Run probes, print JSON, optionally write it; exit 0 only when all pass."""
    parser = argparse.ArgumentParser(description="Synbai CUDA runtime probes.")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)
    import torch

    report = run_all(torch)
    text = json.dumps(report, indent=2)
    print(text)
    if args.out is not None:
        args.out.write_text(text + "\n", encoding="utf-8")
    return 0 if report["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
