"""Fixed benchmark corpus: same seed, prompt and lyrics for every configuration."""

from __future__ import annotations

from typing import List, Sequence

from synbai.benchmark.schema import BenchmarkCase

STANDARD_SEED = 42
STANDARD_DURATIONS_S = (30.0, 60.0, 120.0)
STANDARD_CAPTION = "warm indie pop, acoustic guitar, soft drums, female vocal, uplifting"
STANDARD_LYRICS = (
    "[Verse]\n"
    "Morning light on the window pane\n"
    "Coffee cooling, quiet rain\n"
    "[Chorus]\n"
    "We keep on walking, we keep on singing\n"
    "Every small step, a new beginning\n"
)
STANDARD_BPM = 110
STANDARD_KEYSCALE = "G Major"


def standard_cases(use_lm: bool, durations: Sequence[float] = STANDARD_DURATIONS_S) -> List[BenchmarkCase]:
    """Return one case per duration; ``case_id`` encodes duration and LM mode."""
    mode = "lm" if use_lm else "nolm"
    return [
        BenchmarkCase(
            case_id=f"std-{int(duration)}s-{mode}",
            duration_s=float(duration),
            seed=STANDARD_SEED,
            caption=STANDARD_CAPTION,
            lyrics=STANDARD_LYRICS,
            vocal_language="en",
            bpm=STANDARD_BPM,
            keyscale=STANDARD_KEYSCALE,
            use_lm=use_lm,
        )
        for duration in durations
    ]


def warmup_case(use_lm: bool) -> BenchmarkCase:
    """Short case used once before measurements to absorb CUDA/kernel warm-up."""
    return standard_cases(use_lm, durations=(10.0,))[0]
