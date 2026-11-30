"""Compare two generated audio signals for determinism / cross-runtime equivalence.

CLI: ``python -m synbai.benchmark.audio_compare A.wav B.wav``
"""

from __future__ import annotations

import json
import sys
from typing import Any, Dict, List, Optional

import numpy as np

BIT_EXACT_TOL = 0.0


def compare_signals(a: np.ndarray, b: np.ndarray) -> Dict[str, Any]:
    """Return length match, max abs diff, Pearson correlation and SNR (dB) of ``b`` vs ``a``.

    Signals are truncated to the shorter length; SNR is ``inf`` when identical.
    """
    a = np.asarray(a, dtype=np.float64).reshape(len(a), -1)
    b = np.asarray(b, dtype=np.float64).reshape(len(b), -1)
    same_length = len(a) == len(b)
    n = min(len(a), len(b))
    a, b = a[:n], b[:n]
    diff = a - b
    noise = float(np.mean(diff ** 2))
    signal = float(np.mean(a ** 2))
    if noise == 0.0:
        snr: Optional[float] = float("inf")
    elif signal == 0.0:
        snr = None
    else:
        snr = round(10.0 * np.log10(signal / noise), 2)
    flat_a, flat_b = a.ravel(), b.ravel()
    corr = float(np.corrcoef(flat_a, flat_b)[0, 1]) if flat_a.std() > 0 and flat_b.std() > 0 else None
    max_abs = float(np.max(np.abs(diff))) if n else 0.0
    return {
        "same_length": same_length,
        "samples_compared": n,
        "bit_exact": max_abs <= BIT_EXACT_TOL,
        "max_abs_diff": round(max_abs, 6),
        "correlation": None if corr is None else round(corr, 6),
        "snr_db": snr,
    }


def main(argv: Optional[List[str]] = None) -> int:
    """Load two audio files with soundfile and print the comparison as JSON."""
    import soundfile

    paths = (argv if argv is not None else sys.argv[1:])
    if len(paths) != 2:
        print("usage: python -m synbai.benchmark.audio_compare A.wav B.wav")
        return 2
    (a, sr_a), (b, sr_b) = soundfile.read(paths[0]), soundfile.read(paths[1])
    result = compare_signals(a, b)
    result["sample_rates"] = [sr_a, sr_b]
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
